"""Модули-переключатели: описания, наследование значений, изменение (раздел 6 инструкции).

Значение модуля задаётся на уровнях «глобально → проект → профиль»; на каждом
уровне — «вкл.», «выкл.» или «как у родителя» (нет записи). Итог — значение
самого частного уровня, где оно задано, иначе значение по умолчанию.
Выключенный модуль не запрашивается и не входит в оценку стоимости.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import (
    JSONSEO_PRICE_ADS_PAGE,
    JSONSEO_PRICE_AI_ANSWER,
    JSONSEO_PRICE_SUGGEST,
    JSONSEO_PRICE_WORDSTAT,
)
from app.core.exceptions import InvalidInputError, NotFoundError
from app.core.features import Feature, FeatureScope, FeatureSource
from app.models.feature_setting import GLOBAL_SCOPE_ID
from app.repositories import feature_settings as feature_settings_repository
from app.repositories import profiles as profiles_repository
from app.schemas.features import FeaturesResponse, FeatureStateOut
from app.services.checks.cost import format_rub
from app.services.projects import require_project

# Порядок уровней: от общего к частному (частный переопределяет общий).
SCOPE_ORDER: tuple[FeatureScope, ...] = (
    FeatureScope.GLOBAL,
    FeatureScope.PROJECT,
    FeatureScope.PROFILE,
)
SCOPE_TITLES: dict[FeatureScope, str] = {
    FeatureScope.GLOBAL: "глобально",
    FeatureScope.PROJECT: "проект",
    FeatureScope.PROFILE: "профиль",
    FeatureScope.QUERY_GROUP: "группа запросов",
}
_SOURCE_BY_SCOPE: dict[FeatureScope, FeatureSource] = {
    FeatureScope.GLOBAL: FeatureSource.GLOBAL,
    FeatureScope.PROJECT: FeatureSource.PROJECT,
    FeatureScope.PROFILE: FeatureSource.PROFILE,
    FeatureScope.QUERY_GROUP: FeatureSource.QUERY_GROUP,
}

# Где настраивается модуль: параметры выдачи — вплоть до профиля,
# частотность и сбор данных по сайту — до проекта, служебные — только глобально.
_UP_TO_PROFILE = (FeatureScope.GLOBAL, FeatureScope.PROJECT, FeatureScope.PROFILE)
_UP_TO_PROJECT = (FeatureScope.GLOBAL, FeatureScope.PROJECT)
_GLOBAL_ONLY = (FeatureScope.GLOBAL,)
_FREE = "бесплатно"


@dataclass(frozen=True, slots=True)
class FeatureDefinition:
    """Описание модуля.

    Args:
        feature: Модуль.
        title: Название для интерфейса.
        description: Что делает.
        cost: Стоимость (текст).
        default: Значение, если нигде не задано.
        scopes: Уровни, на которых модуль настраивается.
    """

    feature: Feature
    title: str
    description: str
    cost: str
    default: bool
    scopes: tuple[FeatureScope, ...]


def _per_query(price_text: str, suffix: str = "") -> str:
    """Текст стоимости «… за запрос»."""
    return f"{price_text} за запрос{suffix}"


_WORDSTAT = format_rub(JSONSEO_PRICE_WORDSTAT)

FEATURES: dict[Feature, FeatureDefinition] = {
    item.feature: item
    for item in (
        FeatureDefinition(
            Feature.AI_ANSWERS,
            "ИИ-ответы",
            "ИИ-ответ поисковой системы и цитирование в нём сайта",
            _per_query(f"+{format_rub(JSONSEO_PRICE_AI_ANSWER)}", ", если ответ пришёл"),
            default=True,
            scopes=_UP_TO_PROFILE,
        ),
        FeatureDefinition(
            Feature.FREQUENCY_BASE,
            "Частота",
            "Базовая частотность Вордстата: фраза в любых формах и с хвостами",
            _per_query(_WORDSTAT),
            default=True,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.FREQUENCY_PHRASE,
            '"Частота"',
            "Фразовая частотность: только эти слова, в любых формах",
            _per_query(_WORDSTAT),
            default=True,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.FREQUENCY_EXACT,
            '"!Частота"',
            "Точная частотность: ровно эти слова в этих формах",
            _per_query(_WORDSTAT),
            default=False,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.SEASONALITY,
            "Сезонность",
            "Динамика спроса Вордстата по месяцам",
            _per_query(_WORDSTAT, ", раз в месяц"),
            default=True,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.ADS,
            "Реклама",
            "Рекламодатели и объявления в выдаче",
            f"+{format_rub(JSONSEO_PRICE_ADS_PAGE)} за страницу с рекламой",
            default=True,
            scopes=_UP_TO_PROFILE,
        ),
        FeatureDefinition(
            Feature.SERP_FEATURES,
            "Колдунщики",
            "Все карточки выдачи по порядку и фактическая позиция сайта",
            _FREE,
            default=True,
            scopes=_UP_TO_PROFILE,
        ),
        FeatureDefinition(
            Feature.DISCOVERY,
            "Сбор новых запросов",
            "Подсказки и Вордстат по отслеживаемым запросам (запуск вручную)",
            _per_query(format_rub(JSONSEO_PRICE_SUGGEST)),
            default=False,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.PAGE_AUDIT,
            "Аудит целевых страниц",
            "Загрузка страниц сайта: коды ответа, title, H1, canonical, robots",
            _FREE,
            default=True,
            scopes=_UP_TO_PROJECT,
        ),
        FeatureDefinition(
            Feature.CLOUD_BACKUP,
            "Облачный бэкап",
            "Копии базы на Яндекс Диске или Google Drive",
            _FREE,
            default=False,
            scopes=_GLOBAL_ONLY,
        ),
        FeatureDefinition(
            Feature.MCP_SERVER,
            "MCP-сервер",
            "Доступ Claude к данным программы",
            _FREE,
            default=False,
            scopes=_GLOBAL_ONLY,
        ),
    )
}


@dataclass(frozen=True, slots=True)
class FeatureState:
    """Итоговое значение модуля в контексте.

    Args:
        definition: Описание модуля.
        enabled: Итоговое значение.
        source: Откуда оно взято.
        values: Явные значения на уровнях контекста.
    """

    definition: FeatureDefinition
    enabled: bool
    source: FeatureSource
    values: Mapping[FeatureScope, bool]


def resolve_feature(
    definition: FeatureDefinition, values: Mapping[FeatureScope, bool]
) -> FeatureState:
    """Вычисляет итоговое значение модуля.

    Значения на уровнях, где модуль не настраивается, не учитываются.

    Args:
        definition: Описание модуля.
        values: Явные значения на уровнях контекста.

    Returns:
        Итоговое значение и его источник.
    """
    own = {scope: value for scope, value in values.items() if scope in definition.scopes}
    enabled, source = definition.default, FeatureSource.DEFAULT
    for scope in SCOPE_ORDER:
        if scope in own:
            enabled, source = own[scope], _SOURCE_BY_SCOPE[scope]
    return FeatureState(definition, enabled, source, own)


class FeatureFlags:
    """Итоговые значения всех модулей в контексте (глобально, проект или профиль)."""

    def __init__(self, states: Mapping[Feature, FeatureState]) -> None:
        """Создаёт набор значений.

        Args:
            states: Значение каждого модуля.
        """
        self._states = dict(states)

    def is_enabled(self, feature: Feature) -> bool:
        """Включён ли модуль."""
        return self._states[feature].enabled

    def state(self, feature: Feature) -> FeatureState:
        """Итоговое значение модуля с источником."""
        return self._states[feature]

    def __iter__(self) -> Iterator[FeatureState]:
        """Значения в порядке описания модулей."""
        return iter(self._states.values())


async def _context(
    session: AsyncSession, project_id: int | None, profile_id: int | None
) -> tuple[int | None, list[tuple[FeatureScope, int]]]:
    """Уровни контекста: глобальный, проект, профиль.

    Returns:
        ID проекта (для профиля — его проект) и пары «уровень, ID».

    Raises:
        NotFoundError: Проекта или профиля нет.
        InvalidInputError: Профиль из другого проекта.
    """
    scopes = [(FeatureScope.GLOBAL, GLOBAL_SCOPE_ID)]
    if profile_id is not None:
        profile = await profiles_repository.get(session, profile_id)
        if profile is None:
            raise NotFoundError(f"Профиль {profile_id} не найден")
        if project_id is not None and profile.project_id != project_id:
            raise InvalidInputError(f"Профиль {profile_id} не относится к проекту {project_id}")
        project_id = profile.project_id
    if project_id is not None:
        await require_project(session, project_id)
        scopes.append((FeatureScope.PROJECT, project_id))
    if profile_id is not None:
        scopes.append((FeatureScope.PROFILE, profile_id))
    return project_id, scopes


async def load_flags(
    session: AsyncSession, *, project_id: int | None = None, profile_id: int | None = None
) -> FeatureFlags:
    """Итоговые значения модулей для контекста.

    Args:
        session: Сессия БД.
        project_id: Проект (необязательно).
        profile_id: Профиль (необязательно; проект берётся из него).

    Raises:
        NotFoundError: Проекта или профиля нет.
        InvalidInputError: Профиль из другого проекта.
    """
    _, scopes = await _context(session, project_id, profile_id)
    values: dict[Feature, dict[FeatureScope, bool]] = {}
    for setting in await feature_settings_repository.list_for_scopes(session, scopes):
        try:
            feature = Feature(setting.feature)
        except ValueError:
            continue  # модуль удалён из программы — запись не мешает
        values.setdefault(feature, {})[setting.scope] = setting.enabled
    return FeatureFlags(
        {
            feature: resolve_feature(item, values.get(feature, {}))
            for feature, item in FEATURES.items()
        }
    )


def _to_out(state: FeatureState) -> FeatureStateOut:
    """Значение модуля → ответ API."""
    item = state.definition
    return FeatureStateOut(
        feature=item.feature,
        title=item.title,
        description=item.description,
        cost=item.cost,
        default=item.default,
        scopes=list(item.scopes),
        enabled=state.enabled,
        source=state.source,
        values=dict(state.values),
    )


async def get_features(
    session: AsyncSession, *, project_id: int | None = None, profile_id: int | None = None
) -> FeaturesResponse:
    """Модули для интерфейса: описание, итог, источник, значения на уровнях.

    Raises:
        NotFoundError: Проекта или профиля нет.
        InvalidInputError: Профиль из другого проекта.
    """
    resolved_project_id, _ = await _context(session, project_id, profile_id)
    flags = await load_flags(session, project_id=project_id, profile_id=profile_id)
    return FeaturesResponse(
        project_id=resolved_project_id,
        profile_id=profile_id,
        features=[_to_out(state) for state in flags],
    )


async def set_feature(
    session: AsyncSession,
    scope: FeatureScope,
    scope_id: int,
    feature: Feature,
    enabled: bool | None,
) -> FeaturesResponse:
    """Задаёт значение модуля на уровне.

    Args:
        session: Сессия БД.
        scope: Уровень.
        scope_id: ID проекта или профиля; для глобального уровня — 0.
        feature: Модуль.
        enabled: Вкл. / выкл. / ``None`` — «как у родителя».

    Returns:
        Модули в контексте этого уровня (с новыми итоговыми значениями).

    Raises:
        InvalidInputError: Модуль не настраивается на этом уровне.
        NotFoundError: Проекта или профиля нет.
    """
    definition = FEATURES[feature]
    if scope not in definition.scopes:
        msg = f"Модуль «{definition.title}» нельзя настроить на уровне «{SCOPE_TITLES[scope]}»"
        raise InvalidInputError(msg)
    project_id = scope_id if scope is FeatureScope.PROJECT else None
    profile_id = scope_id if scope is FeatureScope.PROFILE else None
    if scope is FeatureScope.GLOBAL and scope_id != GLOBAL_SCOPE_ID:
        raise InvalidInputError(f"Для глобального уровня ID — {GLOBAL_SCOPE_ID}")
    await _context(session, project_id, profile_id)  # проверка, что объект есть
    await feature_settings_repository.set_value(session, scope, scope_id, feature.value, enabled)
    await session.commit()
    return await get_features(session, project_id=project_id, profile_id=profile_id)
