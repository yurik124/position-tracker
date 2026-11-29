"""Локальный бэкап файла БД (SQLite Online Backup API) с ротацией."""

import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from app.db.types import utc_now

logger = logging.getLogger(__name__)


def backup_database(db_path: Path, backup_dir: Path, prefix: str, keep: int) -> Path:
    """Делает копию БД и удаляет старые копии с тем же префиксом.

    Копия консистентна даже при открытой БД в режиме WAL.

    Args:
        db_path: Путь к файлу БД.
        backup_dir: Папка для копий (создаётся при необходимости).
        prefix: Префикс имени файла копии, например ``pre-migration-``.
        keep: Сколько последних копий с этим префиксом хранить.

    Returns:
        Путь к созданной копии.
    """
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = utc_now().strftime("%Y%m%d-%H%M%S-%f")
    target = backup_dir / f"{prefix}{timestamp}.db"

    with closing(sqlite3.connect(db_path)) as source, closing(sqlite3.connect(target)) as dest:
        source.backup(dest)
    logger.info("Бэкап БД сохранён: %s", target)

    _rotate(backup_dir, prefix, keep)
    return target


def _rotate(backup_dir: Path, prefix: str, keep: int) -> None:
    """Удаляет старые копии, оставляя ``keep`` последних."""
    backups = sorted(backup_dir.glob(f"{prefix}*.db"))
    for old in backups[:-keep] if keep > 0 else backups:
        old.unlink()
        logger.info("Удалён старый бэкап БД: %s", old)
