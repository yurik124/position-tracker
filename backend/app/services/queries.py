"""Запросы проекта: добавление, изменение, массовые действия, списки групп и тегов.

Дубли определяются по нормализованному тексту: регистр, «ё/е» и лишние пробелы
не важны. Хранится текст в том виде, в каком его ввели впервые.
"""

import logging
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import CheckProfile, Query, QueryGroup, QuerySource, Tag
from app.models.query import (
    GROUP_NAME_MAX_LENGTH,
    QUERY_TEXT_MAX_LENGTH,
    TAG_NAME_MAX_LENGTH,
    URL_MAX_LENGTH,
)
from app.repositories import priorities as priorities_repository
from app.repositories import profiles as profiles_repository
from app.repositories import queries as queries_repository
from app.repositories import query_groups as groups_repository
from app.repositories.queries import QueryFilter
from app.schemas.queries import (
    BulkAction,
    BulkActionIn,
    BulkResult,
    GroupOut,
    PriorityOut,
    QueriesAddResult,
    QueryOut,
    QueryPage,
    QuerySort,
    QueryUpdateIn,
    RowIssue,
    TagCountOut,
    TagOut,
)
from app.services.projects import require_project

logger = logging.getLogger(__name__)

_SPACES = re.compile(r"\s+")
# Разделители нескольких тегов в одной строке (ячейке).
_TAG_SEPARATORS = re.compile(r"[;,]")
_URL_PREFIXES = ("http://", "https://", "/")
_DEFAULT_SCHEME = "https://"
# Сколько замечаний по строкам возвращать (остальные — только в счётчиках).
MAX_ISSUES = 100

_SORT_COLUMNS: dict[QuerySort, ColumnElement[Any]] = {
    QuerySort.TEXT: Query.normalized_text.asc(),
    QuerySort.TEXT_DESC: Query.normalized_text.desc(),
    QuerySort.CREATED: Query.id.asc(),
    QuerySort.CREATED_DESC: Query.id.desc(),
}


def clean_text(value: str) -> str:
    """Убирает лишние пробелы: «  купить   ноутбук » → «купить ноутбук»."""
    return _SPACES.sub(" ", value).strip()


def normalize_query_text(value: str) -> str:
    """Текст для поиска дублей: без лишних пробелов, в нижнем регистре, «ё» → «е»."""
    return clean_text(value).lower().replace("ё", "е")


def split_tags(value: str) -> list[str]:
    """Теги из строки: «коммерция; ноутбуки, акции» → три тега (без пустых и повторов)."""
    names = (clean_text(part) for part in _TAG_SEPARATORS.split(value))
    return list(dict.fromkeys(name for name in names if name))


def normalize_target_url(value: str | None) -> str | None:
    """Целевая страница: пусто → ``None``, без схемы → ``https://…``, путь «/…» — как есть.

    Raises:
        InvalidInputError: Адрес слишком длинный или содержит пробелы.
    """
    url = (value or "").strip()
    if not url:
        return None
    if " " in url:
        raise InvalidInputError(f"В адресе целевой страницы есть пробелы: «{url}»")
    if not url.lower().startswith(_URL_PREFIXES):
        url = _DEFAULT_SCHEME + url
    if len(url) > URL_MAX_LENGTH:
        raise InvalidInputError(f"Адрес целевой страницы длиннее {URL_MAX_LENGTH} символов")
    return url


@dataclass(slots=True)
class NewQuery:
    """Запрос для добавления (из списка или из строки файла).

    Args:
        row: Номер строки (для отчёта).
        text: Текст запроса.
        group_name: Группа по названию.
        tag_names: Теги по названию.
        target_url: Целевая страница (как ввели).
        priority_id: Приоритет.
    """

    row: int
    text: str
    group_name: str | None = None
    tag_names: list[str] = field(default_factory=list)
    target_url: str | None = None
    priority_id: int | None = None


def validate_new_query(item: NewQuery) -> str | None:
    """Причина, по которой строку нельзя добавить, или ``None``."""
    text = clean_text(item.text)
    if not text:
        return "пустой запрос"
    if len(text) > QUERY_TEXT_MAX_LENGTH:
        return f"запрос длиннее {QUERY_TEXT_MAX_LENGTH} символов"
    if item.group_name and len(clean_text(item.group_name)) > GROUP_NAME_MAX_LENGTH:
        return f"название группы длиннее {GROUP_NAME_MAX_LENGTH} символов"
    if any(len(clean_text(name)) > TAG_NAME_MAX_LENGTH for name in item.tag_names):
        return f"тег длиннее {TAG_NAME_MAX_LENGTH} символов"
    try:
        normalize_target_url(item.target_url)
    except InvalidInputError as exc:
        return exc.message
    return None


class NameLookup:
    """Группы и теги проекта по названию (без учёта регистра); недостающие создаются."""

    def __init__(
        self, session: AsyncSession, project_id: int, groups: list[QueryGroup], tags: list[Tag]
    ) -> None:
        """Создаёт справочник из уже загруженных групп и тегов."""
        self._session = session
        self._project_id = project_id
        self._groups = {group.name.casefold(): group for group in groups}
        self._tags = {tag.name.casefold(): tag for tag in tags}

    @classmethod
    async def load(cls, session: AsyncSession, project_id: int) -> "NameLookup":
        """Загружает группы и теги проекта."""
        groups = await groups_repository.all_groups(session, project_id)
        tags = await groups_repository.all_tags(session, project_id)
        return cls(session, project_id, groups, tags)

    def group(self, name: str | None) -> QueryGroup | None:
        """Группа по названию; пустое название — ``None``."""
        cleaned = clean_text(name or "")
        if not cleaned:
            return None
        key = cleaned.casefold()
        if key not in self._groups:
            group = QueryGroup(project_id=self._project_id, name=cleaned)
            self._session.add(group)
            self._groups[key] = group
        return self._groups[key]

    def tags(self, names: Iterable[str]) -> list[Tag]:
        """Теги по названиям (без пустых и повторов)."""
        result: dict[str, Tag] = {}
        for name in names:
            cleaned = clean_text(name)
            key = cleaned.casefold()
            if not cleaned or key in result:
                continue
            if key not in self._tags:
                tag = Tag(project_id=self._project_id, name=cleaned)
                self._session.add(tag)
                self._tags[key] = tag
            result[key] = self._tags[key]
        return list(result.values())


def _to_out(query: Query) -> QueryOut:
    """Запрос → ответ API (связи должны быть загружены)."""
    return QueryOut(
        id=query.id,
        text=query.text,
        group_id=query.group_id,
        group_name=query.group.name if query.group else None,
        priority_id=query.priority_id,
        priority_name=query.priority.name if query.priority else None,
        target_url=query.target_url,
        source=query.source,
        created_at=query.created_at,
        tags=sorted((TagOut(id=t.id, name=t.name) for t in query.tags), key=lambda t: t.name),
        profile_ids=sorted(profile.id for profile in query.profiles),
    )


async def resolve_profiles(
    session: AsyncSession, project_id: int, profile_ids: Sequence[int] | None
) -> list[CheckProfile]:
    """Профили для запросов: перечисленные или (если не заданы) все активные.

    Raises:
        InvalidInputError: Среди ID есть профили не из этого проекта.
    """
    if profile_ids is None:
        return await profiles_repository.get_for_project(session, project_id, active_only=True)
    wanted = set(profile_ids)
    profiles = await profiles_repository.get_for_project(session, project_id, wanted)
    missing = wanted - {profile.id for profile in profiles}
    if missing:
        ids = ", ".join(str(item) for item in sorted(missing))
        raise InvalidInputError(f"Профили {ids} не найдены в проекте")
    return profiles


async def require_priority(session: AsyncSession, priority_id: int | None) -> None:
    """Проверяет, что приоритет существует (``None`` — без приоритета).

    Raises:
        InvalidInputError: Приоритета нет.
    """
    if priority_id is not None and await priorities_repository.get(session, priority_id) is None:
        raise InvalidInputError(f"Приоритет {priority_id} не найден")


def _update_existing(query: Query, item: NewQuery, lookup: NameLookup) -> None:
    """Дополняет существующий запрос данными строки: заданные поля заменяются, теги добавляются."""
    if item.group_name and clean_text(item.group_name):
        query.group = lookup.group(item.group_name)
    for tag in lookup.tags(item.tag_names):
        if tag not in query.tags:
            query.tags.append(tag)
    target_url = normalize_target_url(item.target_url)
    if target_url:
        query.target_url = target_url
    if item.priority_id is not None:
        query.priority_id = item.priority_id


async def upsert_queries(
    session: AsyncSession,
    project_id: int,
    items: Sequence[NewQuery],
    profile_ids: Sequence[int] | None,
    *,
    update_existing: bool,
    source: QuerySource,
    issues: list[RowIssue] | None = None,
) -> QueriesAddResult:
    """Добавляет запросы; существующие пропускает или дополняет.

    Args:
        session: Сессия БД.
        project_id: Проект.
        items: Запросы (приоритеты уже проверены).
        profile_ids: Профили для новых запросов; ``None`` — все активные.
        update_existing: Дополнять существующие запросы группой, тегами,
            целевой страницей и приоритетом из строки.
        source: Источник новых запросов.
        issues: Замечания, накопленные до вызова (например, при чтении файла).

    Returns:
        Число добавленных, обновлённых, дублей и замечания по строкам.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Профили не из этого проекта.
    """
    await require_project(session, project_id)
    profiles = await resolve_profiles(session, project_id, profile_ids)
    lookup = await NameLookup.load(session, project_id)
    all_issues = list(issues or [])
    valid: dict[str, NewQuery] = {}
    duplicates = 0
    for item in items:
        reason = validate_new_query(item)
        if reason is not None:
            all_issues.append(RowIssue(row=item.row, text=item.text, reason=reason))
        elif (normalized := normalize_query_text(item.text)) in valid:
            duplicates += 1
        else:
            valid[normalized] = item

    existing = await queries_repository.find_by_normalized(session, project_id, valid.keys())
    added = updated = 0
    for normalized, item in valid.items():
        query = existing.get(normalized)
        if query is None:
            session.add(_new_query(project_id, normalized, item, lookup, profiles, source))
            added += 1
        elif update_existing:
            _update_existing(query, item, lookup)
            updated += 1
        else:
            duplicates += 1
    await session.commit()
    all_issues.sort(key=lambda issue: issue.row)
    logger.info(
        "Запросы проекта %s: добавлено %s, обновлено %s, дублей %s, пропущено строк %s",
        project_id,
        added,
        updated,
        duplicates,
        len(all_issues),
    )
    return QueriesAddResult(
        added=added, updated=updated, duplicates=duplicates, issues=all_issues[:MAX_ISSUES]
    )


def _new_query(
    project_id: int,
    normalized: str,
    item: NewQuery,
    lookup: NameLookup,
    profiles: list[CheckProfile],
    source: QuerySource,
) -> Query:
    """Новый объект запроса."""
    return Query(
        project_id=project_id,
        text=clean_text(item.text),
        normalized_text=normalized,
        group=lookup.group(item.group_name),
        tags=lookup.tags(item.tag_names),
        target_url=normalize_target_url(item.target_url),
        priority_id=item.priority_id,
        source=source,
        profiles=list(profiles),
    )


async def list_queries(
    session: AsyncSession,
    project_id: int,
    query_filter: QueryFilter,
    sort: QuerySort,
    offset: int,
    limit: int,
) -> QueryPage:
    """Страница запросов проекта по фильтру.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    if query_filter.search:
        query_filter = QueryFilter(
            group_id=query_filter.group_id,
            no_group=query_filter.no_group,
            tag_id=query_filter.tag_id,
            profile_id=query_filter.profile_id,
            priority_id=query_filter.priority_id,
            search=normalize_query_text(query_filter.search),
        )
    order_by: list[ColumnElement[Any]] = [_SORT_COLUMNS[sort], Query.id.asc()]
    items, total = await queries_repository.list_page(
        session, project_id, query_filter, order_by, offset, limit
    )
    return QueryPage(
        items=[_to_out(item) for item in items], total=total, offset=offset, limit=limit
    )


async def _require_query(session: AsyncSession, query_id: int) -> Query:
    """Запрос со связями.

    Raises:
        NotFoundError: Запроса нет.
    """
    query = await queries_repository.get(session, query_id)
    if query is None:
        raise NotFoundError(f"Запрос {query_id} не найден")
    return query


async def update_query(session: AsyncSession, query_id: int, data: QueryUpdateIn) -> QueryOut:
    """Меняет запрос: текст, группу, теги, целевую страницу, приоритет и (если заданы) профили.

    Raises:
        NotFoundError: Запроса нет.
        ConflictError: Такой запрос в проекте уже есть.
        InvalidInputError: Пустой текст, неверный адрес, приоритет или профили.
    """
    query = await _require_query(session, query_id)
    text = clean_text(data.text)
    normalized = normalize_query_text(text)
    if not text:
        raise InvalidInputError("Введите текст запроса")
    if normalized != query.normalized_text:
        same = await queries_repository.find_by_normalized(session, query.project_id, [normalized])
        if same:
            raise ConflictError(f"Запрос «{text}» в проекте уже есть")
    await require_priority(session, data.priority_id)
    lookup = await NameLookup.load(session, query.project_id)
    query.text = text
    query.normalized_text = normalized
    query.group = lookup.group(data.group_name)
    query.tags = lookup.tags(data.tag_names)
    query.target_url = normalize_target_url(data.target_url)
    query.priority_id = data.priority_id
    if data.profile_ids is not None:
        query.profiles = await resolve_profiles(session, query.project_id, data.profile_ids)
    await session.commit()
    session.expunge(query)
    return _to_out(await _require_query(session, query_id))


async def delete_query(session: AsyncSession, query_id: int) -> None:
    """Удаляет запрос.

    Raises:
        NotFoundError: Запроса нет.
    """
    query = await _require_query(session, query_id)
    await session.delete(query)
    await session.commit()


async def bulk_action(session: AsyncSession, project_id: int, data: BulkActionIn) -> BulkResult:
    """Массовое действие над запросами проекта (чужие ID пропускаются).

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Неверный приоритет или профили.
    """
    await require_project(session, project_id)
    if data.action is BulkAction.DELETE:
        deleted = await queries_repository.delete_many(session, project_id, data.query_ids)
        await session.commit()
        logger.info("Удалено запросов проекта %s: %s", project_id, deleted)
        return BulkResult(affected=deleted)
    queries = await queries_repository.get_many(session, project_id, data.query_ids)
    lookup = await NameLookup.load(session, project_id)
    if data.action is BulkAction.SET_PRIORITY:
        await require_priority(session, data.priority_id)
    profiles = (
        await resolve_profiles(session, project_id, data.profile_ids)
        if data.action is BulkAction.SET_PROFILES
        else []
    )
    _apply_bulk(queries, data, lookup, profiles)
    await session.commit()
    return BulkResult(affected=len(queries))


def _apply_bulk(
    queries: list[Query], data: BulkActionIn, lookup: NameLookup, profiles: list[CheckProfile]
) -> None:
    """Применяет массовое действие (кроме удаления) к загруженным запросам."""
    group = lookup.group(data.group_name) if data.action is BulkAction.SET_GROUP else None
    tags = lookup.tags(data.tag_names) if data.action is BulkAction.ADD_TAGS else []
    removed = {clean_text(name).casefold() for name in data.tag_names}
    for query in queries:
        match data.action:
            case BulkAction.SET_GROUP:
                query.group = group
            case BulkAction.ADD_TAGS:
                query.tags.extend(tag for tag in tags if tag not in query.tags)
            case BulkAction.REMOVE_TAGS:
                query.tags = [tag for tag in query.tags if tag.name.casefold() not in removed]
            case BulkAction.SET_PROFILES:
                query.profiles = list(profiles)
            case BulkAction.SET_PRIORITY:
                query.priority_id = data.priority_id
            case BulkAction.DELETE:  # обрабатывается отдельно
                pass


async def list_groups(session: AsyncSession, project_id: int) -> list[GroupOut]:
    """Группы проекта с числом запросов.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    rows = await groups_repository.list_groups(session, project_id)
    return [GroupOut(id=group.id, name=group.name, queries_count=count) for group, count in rows]


async def list_tags(session: AsyncSession, project_id: int) -> list[TagCountOut]:
    """Теги проекта с числом запросов.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    rows = await groups_repository.list_tags(session, project_id)
    return [TagCountOut(id=tag.id, name=tag.name, queries_count=count) for tag, count in rows]


async def list_priorities(session: AsyncSession) -> list[PriorityOut]:
    """Уровни приоритета по порядку."""
    rows = await priorities_repository.list_all(session)
    return [PriorityOut(id=item.id, name=item.name, position=item.position) for item in rows]
