"""Окружение Alembic: подключение к БД и запуск миграций.

Логирование здесь не настраивается — им управляет приложение.
"""

import asyncio

from alembic import context
from sqlalchemy.engine import Connection

import app.models  # noqa: F401  # регистрирует модели в Base.metadata
from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import create_engine

target_metadata = Base.metadata


def _settings() -> Settings:
    """Настройки: переданные из кода (``upgrade_database``) или из ``.env``."""
    settings = context.config.attributes.get("settings")
    return settings if isinstance(settings, Settings) else get_settings()


def _run_offline() -> None:
    """Генерация SQL без подключения к БД (``alembic upgrade --sql``)."""
    context.configure(
        url=_settings().database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def _do_run_migrations(connection: Connection) -> None:
    """Запускает миграции на открытом подключении."""
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite не умеет ALTER большинства столбцов
    )
    with context.begin_transaction():
        context.run_migrations()


async def _run_online() -> None:
    """Подключается к БД (без проверки внешних ключей) и применяет миграции."""
    engine = create_engine(_settings(), foreign_keys=False)
    try:
        async with engine.connect() as connection:
            await connection.run_sync(_do_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    _run_offline()
else:
    asyncio.run(_run_online())
