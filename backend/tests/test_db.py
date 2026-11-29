"""Тесты БД: режим WAL, миграции, бэкап перед миграцией, тип UTCDateTime."""

import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine as create_sync_engine

from app.core.config import ROOT_DIR, Settings
from app.core.constants import ALEMBIC_INI_NAME, PRE_MIGRATION_BACKUP_PREFIX
from app.db.backup import backup_database
from app.db.migrate import (
    build_alembic_config,
    get_current_revision,
    get_head_revision,
    upgrade_database,
)
from app.db.session import create_engine
from app.db.types import UTCDateTime


async def test_sqlite_pragmas(settings: Settings) -> None:
    engine = create_engine(settings)
    try:
        async with engine.connect() as connection:
            journal = (await connection.exec_driver_sql("PRAGMA journal_mode")).scalar()
            foreign_keys = (await connection.exec_driver_sql("PRAGMA foreign_keys")).scalar()
    finally:
        await engine.dispose()

    assert journal == "wal"
    assert foreign_keys == 1


def test_upgrade_creates_schema(migrated_settings: Settings) -> None:
    config = build_alembic_config(migrated_settings)
    db_path = migrated_settings.database_path

    assert get_current_revision(db_path) == get_head_revision(config)
    with closing(sqlite3.connect(db_path)) as connection:
        tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master")}
    assert {"app_settings", "region_cache"} <= tables


def test_no_backup_for_new_or_actual_db(settings: Settings) -> None:
    upgrade_database(settings)  # новая БД — бэкапить нечего
    upgrade_database(settings)  # схема актуальна — миграции нет

    assert not settings.backups_dir.exists()


def test_backup_before_migration(migrated_settings: Settings) -> None:
    command.downgrade(build_alembic_config(migrated_settings), "base")

    upgrade_database(migrated_settings)

    backups = list(migrated_settings.backups_dir.glob(f"{PRE_MIGRATION_BACKUP_PREFIX}*.db"))
    assert len(backups) == 1


def test_backup_rotation(tmp_path: Path) -> None:
    db_path = tmp_path / "source.db"
    with closing(sqlite3.connect(db_path)) as connection:
        connection.execute("CREATE TABLE t (x INTEGER)")
        connection.commit()
    backup_dir = tmp_path / "backups"

    for _ in range(4):
        backup_database(db_path, backup_dir, prefix="test-", keep=2)

    assert len(list(backup_dir.glob("test-*.db"))) == 2


def test_alembic_ini_is_ascii() -> None:
    # Alembic читает alembic.ini в кодировке системы: кириллица ломает запуск.
    (ROOT_DIR / ALEMBIC_INI_NAME).read_bytes().decode("ascii")


def test_current_revision_of_missing_db(tmp_path: Path) -> None:
    assert get_current_revision(tmp_path / "missing.db") is None


class TestUTCDateTime:
    dialect = create_sync_engine("sqlite://").dialect

    def test_naive_datetime_rejected(self) -> None:
        with pytest.raises(ValueError, match="часового пояса"):
            UTCDateTime().process_bind_param(datetime(2026, 1, 1), self.dialect)  # noqa: DTZ001

    def test_aware_datetime_converted_to_utc(self) -> None:
        moscow = timezone(timedelta(hours=3))
        value = datetime(2026, 1, 1, 12, 0, tzinfo=moscow)

        stored = UTCDateTime().process_bind_param(value, self.dialect)

        assert stored == datetime(2026, 1, 1, 9, 0)  # noqa: DTZ001

    def test_result_gets_utc(self) -> None:
        naive = datetime(2026, 1, 1, 9, 0)  # noqa: DTZ001

        loaded = UTCDateTime().process_result_value(naive, self.dialect)

        assert loaded == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
        assert loaded is not None
        assert loaded.tzinfo is UTC
