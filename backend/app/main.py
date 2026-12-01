"""Создание приложения FastAPI."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.engines import GoogleClient, YandexClient
from app.clients.jsonseo.http import ApiKeyProvider, JsonSeoTransport
from app.clients.search_engine import SearchEngine, SearchEngineClient
from app.core.config import Settings, get_settings
from app.core.constants import API_V1_PREFIX, APP_NAME, SECRET_JSONSEO_API_KEY
from app.core.exceptions import AppError
from app.core.secrets import SecretStore, create_secret_store
from app.core.version import __version__
from app.db.session import create_engine, create_session_factory
from app.frontend import mount_frontend
from app.services.account import JSONSEO_KEY_TITLE, JsonSeoClientFactory
from app.services.checks.runner import CheckRunner
from app.services.query_import import ImportStore

logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Запуск: подключение к БД. Остановка: закрытие подключений."""
    settings: Settings = app.state.settings
    engine = create_engine(settings)
    app.state.session_factory = create_session_factory(engine)
    http_client = httpx2.AsyncClient()
    _setup_jsonseo(app, http_client)
    runner = _setup_runner(app)
    await runner.recover()
    logger.info(
        "Запуск «%s» %s на http://%s:%s", APP_NAME, __version__, settings.host, settings.port
    )
    logger.info("БД: %s", settings.database_path)
    try:
        yield
    finally:
        await runner.shutdown()
        await http_client.aclose()
        await engine.dispose()
        logger.info("Остановка приложения")


def _setup_jsonseo(app: FastAPI, http_client: httpx2.AsyncClient) -> None:
    """Создаёт клиент jsonseo: один транспорт — общий лимит параллельности.

    Если фабрика клиентов уже задана (в тестах), она не заменяется.
    """
    store: SecretStore = app.state.secret_store

    def default_factory(api_key: ApiKeyProvider) -> JsonSeoClient:
        return JsonSeoClient(JsonSeoTransport(api_key, http_client=http_client))

    factory: JsonSeoClientFactory = app.state.jsonseo_client_factory or default_factory
    app.state.jsonseo_client_factory = factory
    app.state.jsonseo_client = factory(
        lambda: store.require(SECRET_JSONSEO_API_KEY, JSONSEO_KEY_TITLE)
    )


def _setup_runner(app: FastAPI) -> CheckRunner:
    """Создаёт движок проверок с клиентами Яндекса и Google поверх общего клиента jsonseo."""
    client: JsonSeoClient = app.state.jsonseo_client
    engines: dict[SearchEngine, SearchEngineClient] = {
        SearchEngine.YANDEX: YandexClient(client),
        SearchEngine.GOOGLE: GoogleClient(client),
    }
    runner = CheckRunner(app.state.session_factory, engines.__getitem__)
    app.state.check_runner = runner
    app.state.search_clients = engines
    return runner


async def _app_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Превращает ``AppError`` в JSON-ответ ``{"detail": "..."}``."""
    assert isinstance(exc, AppError)
    logger.warning("Ошибка приложения: %s", exc.message)
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


def create_app(
    settings: Settings | None = None,
    *,
    secret_store: SecretStore | None = None,
    jsonseo_client_factory: JsonSeoClientFactory | None = None,
) -> FastAPI:
    """Создаёт приложение FastAPI.

    Миграции здесь не применяются — это делает команда запуска (``app.cli``)
    до старта сервера.

    Args:
        settings: Настройки; если не переданы — читаются из окружения и ``.env``.
        secret_store: Хранилище секретов; по умолчанию — keyring + ``.env``.
        jsonseo_client_factory: Фабрика клиентов jsonseo (в тестах — без сети).

    Returns:
        Готовое приложение с подключёнными маршрутами.
    """
    settings = settings or get_settings()
    app = FastAPI(
        title=APP_NAME,
        version=__version__,
        docs_url=f"{API_V1_PREFIX}/docs",
        openapi_url=f"{API_V1_PREFIX}/openapi.json",
        # Одна схема на модель для запросов и ответов: так типы фронтенда,
        # сгенерированные из OpenAPI, не раздваиваются на «-Input» и «-Output».
        separate_input_output_schemas=False,
        lifespan=_lifespan,
    )
    app.state.settings = settings
    app.state.secret_store = secret_store or create_secret_store(settings)
    app.state.jsonseo_client_factory = jsonseo_client_factory
    app.state.import_store = ImportStore()
    app.add_exception_handler(AppError, _app_error_handler)
    app.include_router(api_router, prefix=API_V1_PREFIX)
    mount_frontend(app, settings.frontend_dist_dir)  # обязательно после маршрутов API
    return app
