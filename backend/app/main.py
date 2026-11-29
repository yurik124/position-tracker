"""Точка входа: создание приложения FastAPI и запуск сервера."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.constants import API_V1_PREFIX, APP_NAME
from app.core.exceptions import AppError
from app.core.logging import setup_logging
from app.core.version import __version__

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Действия при запуске и остановке приложения."""
    settings: Settings = app.state.settings
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logger.info(
        "Запуск «%s» %s на http://%s:%s", APP_NAME, __version__, settings.host, settings.port
    )
    yield
    logger.info("Остановка приложения")


async def _app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Превращает ``AppError`` в JSON-ответ ``{"detail": "..."}``."""
    assert isinstance(exc, AppError)
    logger.warning("Ошибка приложения: %s", exc.message)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def create_app(settings: Settings | None = None) -> FastAPI:
    """Создаёт приложение FastAPI.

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
    return app


def run() -> None:
    """Запускает сервер (команда ``uv run position-tracker``).

    Цикл событий — стандартный asyncio (на Windows это Proactor), без uvloop.
    Автоперезагрузку не включаем: на Windows она переключает цикл на Selector.
    """
    settings = get_settings()
    setup_logging(settings)
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        loop="asyncio",
        log_config=None,
    )


if __name__ == "__main__":
    run()
