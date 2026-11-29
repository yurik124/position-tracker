"""Создание приложения FastAPI."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.constants import API_V1_PREFIX, APP_NAME
from app.core.exceptions import AppError
from app.core.version import __version__
from app.db.session import create_engine, create_session_factory
from app.frontend import mount_frontend

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Запуск: подключение к БД. Остановка: закрытие подключений."""
    settings: Settings = app.state.settings
    engine = create_engine(settings)
    app.state.session_factory = create_session_factory(engine)
    logger.info(
        "Запуск «%s» %s на http://%s:%s", APP_NAME, __version__, settings.host, settings.port
    )
    logger.info("БД: %s", settings.database_path)
    try:
        yield
    finally:
        await engine.dispose()
        logger.info("Остановка приложения")


async def _app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Превращает ``AppError`` в JSON-ответ ``{"detail": "..."}``."""
    assert isinstance(exc, AppError)
    logger.warning("Ошибка приложения: %s", exc.message)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Создаёт приложение FastAPI.

    Миграции здесь не применяются — это делает команда запуска (``app.cli``)
    до старта сервера.

    Args:
        settings: Настройки; если не переданы — читаются из окружения и ``.env``.

    Returns:
        Готовое приложение с подключёнными маршрутами.
    """
    settings = settings or get_settings()
    app = FastAPI(
        title=APP_NAME,
        version=__version__,
        docs_url=f"{API_V1_PREFIX}/docs",
        openapi_url=f"{API_V1_PREFIX}/openapi.json",
        lifespan=_lifespan,
    )
    app.state.settings = settings
    app.add_exception_handler(AppError, _app_error_handler)
    app.include_router(api_router, prefix=API_V1_PREFIX)
    mount_frontend(app, settings.frontend_dist_dir)  # обязательно после маршрутов API
    return app
