"""Служебные запросы к БД."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def ping(session: AsyncSession) -> None:
    """Выполняет простейший запрос к БД.

    Args:
        session: Сессия БД.

    Raises:
        sqlalchemy.exc.SQLAlchemyError: БД недоступна.
    """
    await session.execute(text("SELECT 1"))
