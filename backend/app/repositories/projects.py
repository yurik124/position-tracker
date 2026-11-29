"""Доступ к проектам."""

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import CheckProfile, Project, Query, QueryGroup

# Проект и счётчики: (проект, профилей, запросов).
ProjectRow = tuple[Project, int, int]


def _with_counts() -> Select[Project, int, int]:
    """Запрос проектов с числом профилей и запросов."""
    profiles = (
        select(func.count(CheckProfile.id))
        .where(CheckProfile.project_id == Project.id)
        .scalar_subquery()
    )
    queries = select(func.count(Query.id)).where(Query.project_id == Project.id).scalar_subquery()
    return select(Project, profiles, queries)


async def list_all(session: AsyncSession) -> list[ProjectRow]:
    """Все проекты по названию, со счётчиками."""
    rows = await session.execute(_with_counts().order_by(Project.name))
    return [(project, profiles, queries) for project, profiles, queries in rows]


async def get_with_counts(session: AsyncSession, project_id: int) -> ProjectRow | None:
    """Проект со счётчиками или ``None``."""
    row = (await session.execute(_with_counts().where(Project.id == project_id))).first()
    return None if row is None else (row[0], row[1], row[2])


async def get(session: AsyncSession, project_id: int) -> Project | None:
    """Проект по ID или ``None``."""
    return await session.get(Project, project_id)


async def name_taken(session: AsyncSession, name: str, exclude_id: int | None = None) -> bool:
    """Есть ли другой проект с таким названием (без учёта регистра).

    Сравнение — в Python: ``lower()`` в SQLite не понимает кириллицу.
    Проектов немного, поэтому читаем все названия.

    Args:
        session: Сессия БД.
        name: Название.
        exclude_id: Проект, который не учитывать (при изменении).
    """
    rows = await session.execute(select(Project.id, Project.name))
    wanted = name.casefold()
    return any(
        project_id != exclude_id and project_name.casefold() == wanted
        for project_id, project_name in rows
    )


async def group_ids(session: AsyncSession, project_id: int) -> list[int]:
    """ID групп запросов проекта."""
    rows = await session.execute(select(QueryGroup.id).where(QueryGroup.project_id == project_id))
    return list(rows.scalars())
