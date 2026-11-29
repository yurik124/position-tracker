"""Профили проверки: создание, конструктор, изменение, значения по умолчанию."""

import logging

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.search_engine import Device, SearchEngine
from app.core.constants import DEFAULT_PROFILE_DEPTH_PAGES, PROFILE_DEFAULTS_SETTING_KEY
from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import CheckProfile, FeatureScope
from app.repositories import app_settings as app_settings_repository
from app.repositories import feature_settings as feature_settings_repository
from app.repositories import profiles as profiles_repository
from app.repositories.profiles import ProfileKey, ProfileRow
from app.schemas.profiles import (
    ProfileBatchIn,
    ProfileBatchOut,
    ProfileDefaults,
    ProfileIn,
    ProfileOut,
    SkippedProfile,
)
from app.services.projects import require_project

logger = logging.getLogger(__name__)

# Названия для интерфейса.
ENGINE_TITLES: dict[SearchEngine, str] = {
    SearchEngine.YANDEX: "Яндекс",
    SearchEngine.GOOGLE: "Google",
}
DEVICE_TITLES: dict[Device, str] = {
    Device.DESKTOP: "ПК",
    Device.MOBILE: "Мобильные",
    Device.TABLET: "Планшет",
}
# Устройства, которые поддерживает каждая ПС (у Google нет планшетной выдачи).
ENGINE_DEVICES: dict[SearchEngine, frozenset[Device]] = {
    SearchEngine.YANDEX: frozenset(Device),
    SearchEngine.GOOGLE: frozenset({Device.DESKTOP, Device.MOBILE}),
}

# Значения конструктора, пока пользователь не сохранил свои.
FALLBACK_DEFAULTS = ProfileDefaults(
    engines=[SearchEngine.YANDEX, SearchEngine.GOOGLE],
    devices=[Device.DESKTOP, Device.MOBILE],
    depth_pages=DEFAULT_PROFILE_DEPTH_PAGES,
    break_domain=False,
)

_SKIP_EXISTS = "такой профиль уже есть"
_SKIP_DUPLICATE = "повторяется в списке"


def profile_title(engine: SearchEngine, device: Device, region_name: str) -> str:
    """Название профиля по умолчанию: «Яндекс · ПК · Москва»."""
    return f"{ENGINE_TITLES[engine]} · {DEVICE_TITLES[device]} · {region_name.strip()}"


def unsupported_device_message(engine: SearchEngine, device: Device) -> str | None:
    """Текст ошибки, если ПС не поддерживает устройство, иначе ``None``."""
    if device in ENGINE_DEVICES[engine]:
        return None
    return f"{ENGINE_TITLES[engine]} не поддерживает устройство «{DEVICE_TITLES[device]}»"


def _to_out(row: ProfileRow) -> ProfileOut:
    """Профиль и число запросов → ответ API."""
    profile, queries_count = row
    return ProfileOut(
        id=profile.id,
        project_id=profile.project_id,
        name=profile.name,
        engine=profile.engine,
        device=profile.device,
        region_id=profile.region_id,
        region_name=profile.region_name,
        depth_pages=profile.depth_pages,
        break_domain=profile.break_domain,
        is_active=profile.is_active,
        created_at=profile.created_at,
        queries_count=queries_count,
    )


async def list_profiles(session: AsyncSession, project_id: int) -> list[ProfileOut]:
    """Профили проекта.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    rows = await profiles_repository.list_for_project(session, project_id)
    return [_to_out(row) for row in rows]


async def _get_out(session: AsyncSession, profile_id: int) -> ProfileOut:
    """Профиль по ID для ответа API.

    Raises:
        NotFoundError: Профиля нет.
    """
    row = await profiles_repository.get_with_count(session, profile_id)
    if row is None:
        raise NotFoundError(f"Профиль {profile_id} не найден")
    return _to_out(row)


async def _apply(
    session: AsyncSession, profile: CheckProfile, data: ProfileIn, exclude_id: int | None
) -> None:
    """Проверяет данные и переносит их в объект профиля.

    Raises:
        InvalidInputError: ПС не поддерживает устройство.
        ConflictError: В проекте уже есть профиль с такими ПС, устройством и регионом.
    """
    unsupported = unsupported_device_message(data.engine, data.device)
    if unsupported:
        raise InvalidInputError(unsupported)
    taken = await profiles_repository.existing_keys(session, profile.project_id, exclude_id)
    if (data.engine, data.device, data.region_id) in taken:
        title = profile_title(data.engine, data.device, data.region_name)
        raise ConflictError(f"Профиль «{title}» в проекте уже есть")
    name = (data.name or "").strip()
    profile.name = name or profile_title(data.engine, data.device, data.region_name)
    profile.engine = data.engine
    profile.device = data.device
    profile.region_id = data.region_id
    profile.region_name = data.region_name.strip()
    profile.depth_pages = data.depth_pages
    profile.break_domain = data.break_domain
    profile.is_active = data.is_active


async def create_profile(session: AsyncSession, project_id: int, data: ProfileIn) -> ProfileOut:
    """Создаёт профиль проекта.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: ПС не поддерживает устройство.
        ConflictError: Такой профиль уже есть.
    """
    await require_project(session, project_id)
    profile = CheckProfile(project_id=project_id)
    await _apply(session, profile, data, exclude_id=None)
    session.add(profile)
    await session.commit()
    logger.info("Создан профиль «%s» (проект %s)", profile.name, project_id)
    return await _get_out(session, profile.id)


async def update_profile(session: AsyncSession, profile_id: int, data: ProfileIn) -> ProfileOut:
    """Меняет профиль.

    Raises:
        NotFoundError: Профиля нет.
        InvalidInputError: ПС не поддерживает устройство.
        ConflictError: Другой профиль с такими ПС, устройством и регионом уже есть.
    """
    profile = await profiles_repository.get(session, profile_id)
    if profile is None:
        raise NotFoundError(f"Профиль {profile_id} не найден")
    await _apply(session, profile, data, exclude_id=profile_id)
    await session.commit()
    return await _get_out(session, profile_id)


async def delete_profile(session: AsyncSession, profile_id: int) -> None:
    """Удаляет профиль (запросы остаются, связь с профилем удаляется).

    Raises:
        NotFoundError: Профиля нет.
    """
    profile = await profiles_repository.get(session, profile_id)
    if profile is None:
        raise NotFoundError(f"Профиль {profile_id} не найден")
    await feature_settings_repository.delete_for_scope(session, FeatureScope.PROFILE, [profile_id])
    await session.delete(profile)
    await session.commit()
    logger.info("Удалён профиль «%s»", profile.name)


def _plan_batch(
    data: ProfileBatchIn, taken: set[ProfileKey]
) -> tuple[list[CheckProfile], list[SkippedProfile]]:
    """Раскладывает сочетания конструктора на «создать» и «пропустить».

    Args:
        data: Регионы, устройства, глубина.
        taken: Сочетания, уже занятые в проекте.

    Returns:
        Новые профили (без проекта) и пропущенные сочетания с причиной.
    """
    planned: set[ProfileKey] = set()
    created: list[CheckProfile] = []
    skipped: list[SkippedProfile] = []
    for region in data.regions:
        for device in dict.fromkeys(data.devices):
            title = profile_title(region.engine, device, region.name)
            key: ProfileKey = (region.engine, device, region.id)
            reason = unsupported_device_message(region.engine, device)
            if reason is None and key in taken:
                reason = _SKIP_EXISTS
            if reason is None and key in planned:
                reason = _SKIP_DUPLICATE
            if reason is not None:
                skipped.append(SkippedProfile(name=title, reason=reason))
                continue
            planned.add(key)
            created.append(
                CheckProfile(
                    name=title,
                    engine=region.engine,
                    device=device,
                    region_id=region.id,
                    region_name=region.name.strip(),
                    depth_pages=data.depth_pages,
                    break_domain=data.break_domain,
                    is_active=True,
                )
            )
    return created, skipped


async def create_profiles_batch(
    session: AsyncSession, project_id: int, data: ProfileBatchIn
) -> ProfileBatchOut:
    """Конструктор: создаёт профили для всех сочетаний «регион × устройство».

    Сочетания, которые уже есть в проекте или не поддерживаются ПС
    (планшет в Google), пропускаются с объяснением.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    taken = await profiles_repository.existing_keys(session, project_id)
    new_profiles, skipped = _plan_batch(data, taken)
    for profile in new_profiles:
        profile.project_id = project_id
    session.add_all(new_profiles)
    await session.commit()
    logger.info(
        "Конструктор профилей (проект %s): создано %s, пропущено %s",
        project_id,
        len(new_profiles),
        len(skipped),
    )
    created = [await _get_out(session, profile.id) for profile in new_profiles]
    return ProfileBatchOut(created=created, skipped=skipped)


async def get_defaults(session: AsyncSession) -> ProfileDefaults:
    """Значения конструктора по умолчанию (сохранённые или встроенные)."""
    value = await app_settings_repository.get_value(session, PROFILE_DEFAULTS_SETTING_KEY)
    if value is None:
        return FALLBACK_DEFAULTS
    try:
        return ProfileDefaults.model_validate(value)
    except ValidationError:
        logger.warning("Сохранённые значения конструктора профилей неверны — беру встроенные")
        return FALLBACK_DEFAULTS


async def save_defaults(session: AsyncSession, data: ProfileDefaults) -> ProfileDefaults:
    """Сохраняет значения конструктора по умолчанию."""
    await app_settings_repository.set_value(
        session, PROFILE_DEFAULTS_SETTING_KEY, data.model_dump(mode="json")
    )
    await session.commit()
    return data
