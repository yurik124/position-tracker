"""Доступ к группам и тегам запросов."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Query, QueryGroup, Tag, query_tags


async def list_groups(session: AsyncSession, project_id: int) -> list[tuple[QueryGroup, int]]:
    """Группы проекта по названию, с числом запросов."""
    count = select(func.count(Query.id)).where(Query.group_id == QueryGroup.id).scalar_subquery()
    rows = await session.execute(
        select(QueryGroup, count)
        .where(QueryGroup.project_id == project_id)
        .order_by(QueryGroup.name)
    )
    return [(group, queries) for group, queries in rows]


async def list_tags(session: AsyncSession, project_id: int) -> list[tuple[Tag, int]]:
    """Теги проекта по названию, с числом запросов."""
    count = (
        select(func.count())
        .select_from(query_tags)
        .where(query_tags.c.tag_id == Tag.id)
        .scalar_subquery()
    )
    rows = await session.execute(
        select(Tag, count).where(Tag.project_id == project_id).order_by(Tag.name)
    )
    return [(tag, queries) for tag, queries in rows]


async def all_groups(session: AsyncSession, project_id: int) -> list[QueryGroup]:
    """Все группы проекта (для поиска по названию)."""
    rows = await session.execute(select(QueryGroup).where(QueryGroup.project_id == project_id))
    return list(rows.scalars())


async def all_tags(session: AsyncSession, project_id: int) -> list[Tag]:
    """Все теги проекта (для поиска по названию)."""
    rows = await session.execute(select(Tag).where(Tag.project_id == project_id))
    return list(rows.scalars())
