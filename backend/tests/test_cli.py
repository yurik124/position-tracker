"""Тесты команды position-tracker (миграции и запуск сервера)."""

import json
from pathlib import Path
from typing import Any

import pytest
import uvicorn

from app import cli
from app.core.config import Settings


@pytest.fixture
def cli_settings(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> Settings:
    """Команда работает с временной папкой данных, а не с настоящей БД."""
    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    return settings


def test_migrate_creates_database(cli_settings: Settings) -> None:
    cli.main(["migrate"])

    assert cli_settings.database_path.exists()


def test_serve_migrates_and_runs_server(
    cli_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: dict[str, Any] = {}
    opened: list[str] = []
    monkeypatch.setattr(uvicorn, "run", lambda _app, **kwargs: calls.update(kwargs))
    monkeypatch.setattr(cli, "_open_browser_later", opened.append)

    cli.main(["serve", "--open"])

    assert cli_settings.database_path.exists()
    assert calls["host"] == cli_settings.host
    assert calls["port"] == cli_settings.port
    assert calls["loop"] == "asyncio"
    assert opened == [f"http://{cli_settings.host}:{cli_settings.port}"]


@pytest.mark.usefixtures("cli_settings")
def test_serve_without_open_does_not_open_browser(monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    monkeypatch.setattr(uvicorn, "run", lambda _app, **_kwargs: None)
    monkeypatch.setattr(cli, "_open_browser_later", opened.append)

    cli.main([])

    assert opened == []


def test_openapi_writes_schema(cli_settings: Settings, tmp_path: Path) -> None:
    output = tmp_path / "out" / "openapi.json"

    cli.main(["openapi", "--output", str(output)])

    schema = json.loads(output.read_text(encoding="utf-8"))
    assert "/api/v1/health" in schema["paths"]
    assert "HealthResponse" in schema["components"]["schemas"]
    assert not cli_settings.database_path.exists()  # БД для схемы не нужна


@pytest.mark.usefixtures("cli_settings")
def test_openapi_is_stable(tmp_path: Path) -> None:
    first, second = tmp_path / "a.json", tmp_path / "b.json"

    cli.main(["openapi", "--output", str(first)])
    cli.main(["openapi", "--output", str(second)])

    assert first.read_bytes() == second.read_bytes()
