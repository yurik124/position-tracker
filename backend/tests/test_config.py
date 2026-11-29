"""Тесты настроек запуска."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import ROOT_DIR, Settings
from app.core.constants import DB_FILE_NAME, DEFAULT_HOST, DEFAULT_PORT


def test_defaults(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path)

    assert settings.host == DEFAULT_HOST
    assert settings.port == DEFAULT_PORT
    assert settings.database_path == tmp_path / DB_FILE_NAME
    assert settings.database_url.startswith("sqlite+aiosqlite:///")


@pytest.mark.parametrize("host", ["0.0.0.0", "192.168.1.10", "example.com"])
def test_external_host_rejected(host: str) -> None:
    with pytest.raises(ValidationError, match="запрещён"):
        Settings(host=host)


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "::1"])
def test_local_host_allowed(host: str) -> None:
    assert Settings(host=host).host == host


def test_relative_paths_resolved_from_root() -> None:
    settings = Settings(data_dir=Path("my-data"))

    assert settings.data_dir == (ROOT_DIR / "my-data").resolve()


def test_port_out_of_range_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(port=70000)
