"""Служебный сервис: состояние сервера и версия приложения."""

from app.core.constants import APP_NAME
from app.core.version import __version__
from app.schemas.system import HealthResponse, VersionResponse


def get_health() -> HealthResponse:
    """Возвращает состояние сервера.

    На этапе 3 сюда добавится проверка подключения к БД.

    Returns:
        Ответ ``{"status": "ok"}``.
    """
    return HealthResponse(status="ok")


def get_version() -> VersionResponse:
    """Возвращает название и версию приложения.

    Returns:
        Название и версия из ``core/version.py``.
    """
    return VersionResponse(name=APP_NAME, version=__version__)
