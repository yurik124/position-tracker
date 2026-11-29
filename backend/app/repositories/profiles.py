"""Доступ к профилям проверки."""

from collections.abc import Collection

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.search_engine import Device, SearchEngine
from app.models import CheckProfile, query_profiles

# Профиль и число его запросов.
ProfileRow = tuple[CheckProfile, int]
# Что делает профиль уникальным в проекте.
ProfileKey = tuple[SearchEngine, Device, int]


def _with_counts() -> Select[CheckProfile, int]:
    """Запрос профилей с числом запросов."""
    queries = (
        select(func.count())
        .select_from(query_profiles)
        .where(query_profiles.c.profile_id == CheckProfile.id)
        .scalar_subquery()
    )
    return select(CheckProfile, queries)


async def list_for_project(session: AsyncSession, project_id: int) -> list[ProfileRow]:
    """Профили проекта в порядке создания, с числом запросов."""
    statement = (
        _with_counts().where(CheckProfile.project_id == project_id).order_by(CheckProfile.id)
    )
    rows = await session.execute(statement)
    return [(profile, count) for profile, count in rows]


async def get_with_count(session: AsyncSession, profile_id: int) -> ProfileRow | None:
    """Профиль с числом запросов или ``None``."""
    row = (await session.execute(_with_counts().where(CheckProfile.id == profile_id))).first()
    return None if row is None else (row[0], row[1])


async def get(session: AsyncSession, profile_id: int) -> CheckProfile | None:
    """Профиль по ID или ``None``."""
    return await session.get(CheckProfile, profile_id)


async def ids_for_project(session: AsyncSession, project_id: int) -> list[int]:
    """ID профилей проекта."""
    rows = await session.execute(
        select(CheckProfile.id).where(CheckProfile.project_id == project_id)
    )
    return list(rows.scalars())


async def existing_keys(
    session: AsyncSession, project_id: int, exclude_id: int | None = None
) -> set[ProfileKey]:
    """Сочетания «ПС, устройство, регион», уже занятые профилями проекта.

    Args:
        session: Сессия БД.
        project_id: Проект.
        exclude_id: Профиль, который не учитывать (при изменении).
    """
    statement = select(CheckProfile.engine, CheckProfile.device, CheckProfile.region_id).where(
        CheckProfile.project_id == project_id
    )
    if exclude_id is not None:
        statement = statement.where(CheckProfile.id != exclude_id)
    rows = await session.execute(statement)
    return {(engine, device, region_id) for engine, device, region_id in rows}


async def get_for_project(
    session: AsyncSession,
    project_id: int,
    profile_ids: Collection[int] | None = None,
    *,
    active_only: bool = False,
) -> list[CheckProfile]:
    """Профили проекта: все, только активные или только перечисленные.

    Args:
        session: Сессия БД.
        project_id: Проект.
        profile_ids: Нужные ID; чужие и несуществующие пропускаются.
        active_only: Только активные профили.
    """
    statement = select(CheckProfile).where(CheckProfile.project_id == project_id)
    if profile_ids is not None:
        statement = statement.where(CheckProfile.id.in_(list(profile_ids)))
    if active_only:
        statement = statement.where(CheckProfile.is_active.is_(True))
    rows = await session.execute(statement.order_by(CheckProfile.id))
    return list(rows.scalars())
