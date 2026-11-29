"""Общие фикстуры тестов: временная папка данных, миграции, клиент API."""

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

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


JSONSEO_FIXTURES_DIR = Path(__file__).parent / "fixtures" / "jsonseo"


@pytest.fixture
def jsonseo_fixture() -> Callable[..., dict[str, Any]]:
    """Загрузчик JSON-фикстур jsonseo: ``jsonseo_fixture("balance", kind="synthetic")``."""

    def load(name: str, kind: str = "synthetic") -> dict[str, Any]:
        path = JSONSEO_FIXTURES_DIR / kind / f"{name}.json"
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    return load
