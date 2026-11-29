"""Доступ к запросам проекта."""

from collections.abc import Collection, Iterator, Sequence
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Select, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlalchemy.sql.elements import ColumnElement

from app.core.constants import SQL_IN_CHUNK_SIZE
from app.models import Query, query_profiles, query_tags

# Экранирование для LIKE: «%» и «_» в строке поиска — обычные символы.
_LIKE_ESCAPE = "\\"


@dataclass(frozen=True, slots=True)
class QueryFilter:
    """Фильтр списка запросов.

    Args:
        group_id: Только эта группа.
        no_group: Только запросы без группы.
        tag_id: Только с этим тегом.
        profile_id: Только проверяемые в этом профиле.
        priority_id: Только с этим приоритетом.
        search: Подстрока нормализованного текста.
    """

    group_id: int | None = None
    no_group: bool = False
    tag_id: int | None = None
    profile_id: int | None = None
    priority_id: int | None = None
    search: str | None = None


def chunks[T](items: Sequence[T], size: int = SQL_IN_CHUNK_SIZE) -> Iterator[Sequence[T]]:
    """Делит список на части (SQLite ограничивает число параметров запроса)."""
    for start in range(0, len(items), size):
        yield items[start : start + size]


def _conditions(project_id: int, query_filter: QueryFilter) -> list[ColumnElement[bool]]:
    """Условия WHERE для фильтра."""
    conditions: list[ColumnElement[bool]] = [Query.project_id == project_id]
    if query_filter.no_group:
        conditions.append(Query.group_id.is_(None))
    elif query_filter.group_id is not None:
        conditions.append(Query.group_id == query_filter.group_id)
    if query_filter.priority_id is not None:
        conditions.append(Query.priority_id == query_filter.priority_id)
    if query_filter.tag_id is not None:
        tagged = select(query_tags.c.query_id).where(query_tags.c.tag_id == query_filter.tag_id)
        conditions.append(Query.id.in_(tagged))
    if query_filter.profile_id is not None:
        checked = select(query_profiles.c.query_id).where(
            query_profiles.c.profile_id == query_filter.profile_id
        )
        conditions.append(Query.id.in_(checked))
    if query_filter.search:
        escaped = (
            query_filter.search.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
            .replace("%", f"{_LIKE_ESCAPE}%")
            .replace("_", f"{_LIKE_ESCAPE}_")
        )
        conditions.append(Query.normalized_text.like(f"%{escaped}%", escape=_LIKE_ESCAPE))
    return conditions


def _with_relations(statement: Select[Query]) -> Select[Query]:
    """Загрузка группы, приоритета, тегов и профилей одним махом."""
    return statement.options(
        selectinload(Query.group),
        selectinload(Query.priority),
        selectinload(Query.tags),
        selectinload(Query.profiles),
    )


async def list_page(
    session: AsyncSession,
    project_id: int,
    query_filter: QueryFilter,
    order_by: Sequence[ColumnElement[Any]],
    offset: int,
    limit: int,
) -> tuple[list[Query], int]:
    """Страница запросов и общее число по фильтру.

    Args:
        session: Сессия БД.
        project_id: Проект.
        query_filter: Фильтр.
        order_by: Сортировка.
        offset: Смещение.
        limit: Размер страницы.
    """
    conditions = _conditions(project_id, query_filter)
    total = (await session.execute(select(func.count(Query.id)).where(*conditions))).scalar_one()
    statement = select(Query).where(*conditions).order_by(*order_by).offset(offset).limit(limit)
    rows = await session.execute(_with_relations(statement))
    return list(rows.scalars()), total


async def get(session: AsyncSession, query_id: int) -> Query | None:
    """Запрос со связями или ``None``."""
    rows = await session.execute(_with_relations(select(Query).where(Query.id == query_id)))
    return rows.scalar_one_or_none()


async def get_many(session: AsyncSession, project_id: int, query_ids: Sequence[int]) -> list[Query]:
    """Запросы проекта по ID (со связями); чужие и несуществующие ID пропускаются."""
    result: list[Query] = []
    for part in chunks(list(dict.fromkeys(query_ids))):
        statement = select(Query).where(Query.project_id == project_id, Query.id.in_(part))
        result.extend((await session.execute(_with_relations(statement))).scalars())
    return result


async def find_by_normalized(
    session: AsyncSession, project_id: int, normalized: Collection[str]
) -> dict[str, Query]:
    """Существующие запросы проекта по нормализованному тексту (со связями)."""
    found: dict[str, Query] = {}
    for part in chunks(list(normalized)):
        statement = select(Query).where(
            Query.project_id == project_id, Query.normalized_text.in_(part)
        )
        for query in (await session.execute(_with_relations(statement))).scalars():
            found[query.normalized_text] = query
    return found


async def delete_many(session: AsyncSession, project_id: int, query_ids: Sequence[int]) -> int:
    """Удаляет запросы проекта (без commit).

    Returns:
        Сколько удалено.
    """
    deleted = 0
    for part in chunks(list(dict.fromkeys(query_ids))):
        statement = (
            delete(Query)
            .where(Query.project_id == project_id, Query.id.in_(part))
            .returning(Query.id)
        )
        deleted += len((await session.execute(statement)).all())
    return deleted


async def pairs_for_profiles(
    session: AsyncSession,
    project_id: int,
    profile_ids: Sequence[int],
    query_ids: Sequence[int] | None = None,
) -> list[tuple[int, int]]:
    """Пары «запрос, профиль» проекта: какие запросы проверяются в каких профилях.

    Args:
        session: Сессия БД.
        project_id: Проект.
        profile_ids: Профили.
        query_ids: Только эти запросы; ``None`` — все запросы проекта.

    Returns:
        Пары (ID запроса, ID профиля), упорядоченные по профилю и тексту запроса.
    """
    if not profile_ids:
        return []
    base = (
        select(query_profiles.c.query_id, query_profiles.c.profile_id)
        .join(Query, Query.id == query_profiles.c.query_id)
        .where(Query.project_id == project_id, query_profiles.c.profile_id.in_(profile_ids))
        .order_by(query_profiles.c.profile_id, Query.normalized_text)
    )
    if query_ids is None:
        rows = await session.execute(base)
        return [(query_id, profile_id) for query_id, profile_id in rows]
    pairs: list[tuple[int, int]] = []
    for part in chunks(list(dict.fromkeys(query_ids))):
        rows = await session.execute(base.where(query_profiles.c.query_id.in_(part)))
        pairs.extend((query_id, profile_id) for query_id, profile_id in rows)
    return pairs
