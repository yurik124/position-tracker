"""Подключение к SQLite: движок, фабрика сессий, зависимость FastAPI."""

from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy import event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import ConnectionPoolEntry

from app.core.config import Settings
from app.core.constants import SQLITE_BUSY_TIMEOUT_MS


def create_engine(settings: Settings, *, foreign_keys: bool = True) -> AsyncEngine:
    """Создаёт асинхронный движок SQLite.

    При каждом подключении включаются режим WAL (чтение не блокирует запись),
    ожидание блокировки и, по умолчанию, проверка внешних ключей.

    Args:
        settings: Настройки (путь к БД).
        foreign_keys: Включать ли проверку внешних ключей. Для миграций
            выключается: режим batch пересоздаёт таблицы.

    Returns:
        Асинхронный движок SQLAlchemy.
    """
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_async_engine(settings.database_url)
    pragmas = [
        "PRAGMA journal_mode=WAL",
        f"PRAGMA busy_timeout={SQLITE_BUSY_TIMEOUT_MS}",
        f"PRAGMA foreign_keys={'ON' if foreign_keys else 'OFF'}",
    ]

    @event.listens_for(engine.sync_engine, "connect")
    def _set_sqlite_pragmas(
        dbapi_connection: DBAPIConnection, _record: ConnectionPoolEntry
    ) -> None:
        cursor = dbapi_connection.cursor()
        for pragma in pragmas:
            cursor.execute(pragma)
        cursor.close()

    return engine


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    """Создаёт фабрику сессий для движка.

    Args:
        engine: Асинхронный движок.

    Returns:
        Фабрика сессий; объекты не «протухают» после commit.
    """
    return async_sessionmaker(engine, expire_on_commit=False)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Зависимость FastAPI: сессия БД на время запроса.

    Фабрика берётся из ``app.state`` (создаётся при запуске приложения),
    поэтому глобального состояния нет и в тестах легко подменить БД.

    Yields:
        Асинхронная сессия SQLAlchemy.
    """
    session_factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    async with session_factory() as session:
        yield session
