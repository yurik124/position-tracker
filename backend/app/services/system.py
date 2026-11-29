"""Служебный сервис: состояние сервера и версия приложения."""

import logging

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import APP_NAME
from app.core.version import __version__
from app.repositories import system as system_repository
from app.schemas.system import HealthResponse, VersionResponse

logger = logging.getLogger(__name__)


async def get_health(session: AsyncSession) -> HealthResponse:
    """Проверяет состояние сервера и доступность БД.

    Args:
        session: Сессия БД.

    Returns:
        ``status`` и ``database``: ``ok`` или ``error``.
    """
    try:
        await system_repository.ping(session)
    except SQLAlchemyError:
        logger.exception("БД недоступна")
        return HealthResponse(status="error", database="error")
    return HealthResponse(status="ok", database="ok")


def get_version() -> VersionResponse:
    """Возвращает название и версию приложения.

    Returns:
        Название и версия из ``core/version.py``.
    """
    return VersionResponse(name=APP_NAME, version=__version__)
