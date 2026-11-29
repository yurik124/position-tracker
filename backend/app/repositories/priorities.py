"""Доступ к приоритетам."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Priority


async def list_all(session: AsyncSession) -> list[Priority]:
    """Приоритеты по порядку (сначала самый высокий)."""
    rows = await session.execute(select(Priority).order_by(Priority.position, Priority.id))
    return list(rows.scalars())


async def get(session: AsyncSession, priority_id: int) -> Priority | None:
    """Приоритет по ID или ``None``."""
    return await session.get(Priority, priority_id)
