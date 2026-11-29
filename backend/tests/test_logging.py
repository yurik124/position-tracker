"""Тесты настройки логирования."""

import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.config import Settings
from app.core.logging import setup_logging


@pytest.fixture
def configured_logging(tmp_path: Path) -> Iterator[None]:
    """Настраивает логи во временную папку и возвращает всё как было (файл закрывается)."""
    root = logging.getLogger()
    handlers, level = list(root.handlers), root.level
    setup_logging(Settings(data_dir=tmp_path / "data", logs_dir=tmp_path / "logs"))
    yield
    for handler in root.handlers:
        if handler not in handlers:
            handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.mark.usefixtures("configured_logging")
@pytest.mark.parametrize("name", ["httpx2", "httpcore2", "uvicorn.access"])
def test_noisy_loggers_only_warnings(name: str) -> None:
    logger = logging.getLogger(name)
    assert not logger.isEnabledFor(logging.INFO)
    assert logger.isEnabledFor(logging.WARNING)
