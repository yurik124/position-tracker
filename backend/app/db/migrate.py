"""Применение миграций Alembic из кода (при запуске программы).

Перед миграцией существующей БД делается локальный бэкап.

Важно: Alembic читает ``alembic.ini`` в кодировке системы (на Windows —
cp1251/cp1252), а не в UTF-8. Поэтому в ``alembic.ini`` — только ASCII,
кириллица там ломает запуск (это проверяет тест).

Новая миграция после изменения моделей::

    uv run alembic revision --autogenerate -m "описание"
"""

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.core.config import ROOT_DIR, Settings
from app.core.constants import (
    ALEMBIC_INI_NAME,
    PRE_MIGRATION_BACKUP_PREFIX,
    PRE_MIGRATION_BACKUPS_KEEP,
)
from app.db.backup import backup_database

logger = logging.getLogger(__name__)


def build_alembic_config(settings: Settings) -> Config:
    """Создаёт конфигурацию Alembic с адресом БД из настроек.

    Args:
        settings: Настройки приложения.

    Returns:
        Конфигурация Alembic.
    """
    config = Config(str(ROOT_DIR / ALEMBIC_INI_NAME))
    # env.py берёт отсюда путь к БД (важно для тестов с временной БД).
    config.attributes["settings"] = settings
    return config


def get_current_revision(db_path: Path) -> str | None:
    """Возвращает текущую ревизию схемы БД.

    Args:
        db_path: Путь к файлу БД.

    Returns:
        Номер ревизии или ``None``, если БД ещё нет или миграции не применялись.
    """
    if not db_path.exists():
        return None
    with closing(sqlite3.connect(db_path)) as connection:
        try:
            row = connection.execute("SELECT version_num FROM alembic_version").fetchone()
        except sqlite3.OperationalError:
            return None
    return str(row[0]) if row else None


def get_head_revision(config: Config) -> str | None:
    """Возвращает последнюю ревизию из папки миграций."""
    return ScriptDirectory.from_config(config).get_current_head()


def upgrade_database(settings: Settings) -> None:
    """Обновляет схему БД до последней ревизии.

    Если БД уже существует и её нужно менять — сначала делается бэкап
    в папку ``data/backups`` (хранятся последние копии).

    Args:
        settings: Настройки приложения.
    """
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    config = build_alembic_config(settings)
    db_path = settings.database_path
    current = get_current_revision(db_path)
    head = get_head_revision(config)

    if current == head:
        logger.info("Схема БД актуальна (ревизия %s)", current)
        return

    if db_path.exists() and db_path.stat().st_size > 0:
        backup_database(
            db_path,
            settings.backups_dir,
            PRE_MIGRATION_BACKUP_PREFIX,
            PRE_MIGRATION_BACKUPS_KEEP,
        )

    logger.info("Миграция БД: %s → %s", current or "пустая БД", head)
    command.upgrade(config, "head")
    logger.info("Миграция БД завершена")
