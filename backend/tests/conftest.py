"""Общие фикстуры тестов: временная папка данных, миграции, клиент API."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.db.migrate import upgrade_database
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Настройки с временными папками данных и логов (настоящая БД не трогается)."""
    return Settings(data_dir=tmp_path / "data", logs_dir=tmp_path / "logs")


@pytest.fixture
def migrated_settings(settings: Settings) -> Settings:
    """Настройки с уже применёнными миграциями."""
    upgrade_database(settings)
    return settings


@pytest.fixture
def client(migrated_settings: Settings) -> Iterator[TestClient]:
    """Клиент API; при входе выполняется запуск приложения (lifespan)."""
    with TestClient(create_app(migrated_settings)) as test_client:
        yield test_client
