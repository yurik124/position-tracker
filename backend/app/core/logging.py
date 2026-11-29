"""Настройка логирования: консоль и файл с ротацией (UTF-8)."""

import logging.config
from typing import Any

from app.core.config import Settings
from app.core.constants import LOG_BACKUP_COUNT, LOG_FILE_NAME, LOG_FORMAT, LOG_MAX_BYTES


def setup_logging(settings: Settings) -> None:
    """Настраивает корневой логгер и логгеры uvicorn.

    Создаёт папку логов, если её нет. Файл ротируется по размеру.

    Args:
        settings: Настройки приложения (уровень логов, папка логов).
    """
    settings.logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = settings.logs_dir / LOG_FILE_NAME

    config: dict[str, Any] = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {"default": {"format": LOG_FORMAT}},
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "formatter": "default",
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "formatter": "default",
                "filename": str(log_file),
                "maxBytes": LOG_MAX_BYTES,
                "backupCount": LOG_BACKUP_COUNT,
                "encoding": "utf-8",
            },
        },
        "root": {"level": settings.log_level, "handlers": ["console", "file"]},
        "loggers": {
            # Логи uvicorn идут через корневой логгер, без своих обработчиков.
            "uvicorn": {"handlers": [], "propagate": True},
            "uvicorn.error": {"handlers": [], "propagate": True},
            "uvicorn.access": {"handlers": [], "propagate": True, "level": "WARNING"},
            # HTTP-клиент пишет каждый запрос на английском — свой журнал запросов к jsonseo
            # ведёт транспорт (уровень DEBUG), а отсюда нужны только предупреждения.
            "httpx2": {"handlers": [], "propagate": True, "level": "WARNING"},
            "httpcore2": {"handlers": [], "propagate": True, "level": "WARNING"},
        },
    }
    logging.config.dictConfig(config)
