"""Доступ к быстрым проверкам."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import QuickCheck


async def get(session: AsyncSession, check_id: int) -> QuickCheck | None:
    """Быстрая проверка по ID или ``None``."""
    return await session.get(QuickCheck, check_id)


async def list_recent(session: AsyncSession, project_id: int, limit: int) -> list[QuickCheck]:
    """Последние быстрые проверки проекта (сначала новые)."""
    rows = await session.execute(
        select(QuickCheck)
        .where(QuickCheck.project_id == project_id)
        .order_by(QuickCheck.id.desc())
        .limit(limit)
    )
    return list(rows.scalars())
