"""Общие зависимости маршрутов API.

Объекты с состоянием (хранилище секретов, клиент jsonseo) создаются при запуске
приложения и лежат в ``app.state`` — в тестах их легко подменить.
"""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.search_engine import SearchEngine, SearchEngineClient
from app.core.secrets import SecretStore
from app.db.session import get_session
from app.services.account import JsonSeoClientFactory
from app.services.checks.runner import CheckRunner, SearchClientFactory
from app.services.query_import import ImportStore

SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_secret_store(request: Request) -> SecretStore:
    """Хранилище секретов приложения."""
    store: SecretStore = request.app.state.secret_store
    return store


def get_jsonseo_client(request: Request) -> JsonSeoClient:
    """Клиент jsonseo с ключом из хранилища (общий лимит параллельности)."""
    client: JsonSeoClient = request.app.state.jsonseo_client
    return client


def get_jsonseo_client_factory(request: Request) -> JsonSeoClientFactory:
    """Фабрика клиентов jsonseo с заданным ключом (для проверки нового ключа)."""
    factory: JsonSeoClientFactory = request.app.state.jsonseo_client_factory
    return factory


def get_check_runner(request: Request) -> CheckRunner:
    """Движок проверок позиций (один на приложение)."""
    runner: CheckRunner = request.app.state.check_runner
    return runner


def get_search_clients(request: Request) -> SearchClientFactory:
    """Клиент поисковой системы по её названию (Яндекс, Google)."""
    engines: dict[SearchEngine, SearchEngineClient] = request.app.state.search_clients
    return engines.__getitem__


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    """Фабрика сессий — для долгих ответов (SSE), где сессия нужна на каждый шаг."""
    factory: async_sessionmaker[AsyncSession] = request.app.state.session_factory
    return factory


def get_import_store(request: Request) -> ImportStore:
    """Разобранные файлы импорта, ожидающие подтверждения."""
    store: ImportStore = request.app.state.import_store
    return store


SecretStoreDep = Annotated[SecretStore, Depends(get_secret_store)]
JsonSeoClientDep = Annotated[JsonSeoClient, Depends(get_jsonseo_client)]
JsonSeoClientFactoryDep = Annotated[JsonSeoClientFactory, Depends(get_jsonseo_client_factory)]
ImportStoreDep = Annotated[ImportStore, Depends(get_import_store)]
CheckRunnerDep = Annotated[CheckRunner, Depends(get_check_runner)]
SessionFactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]
SearchClientsDep = Annotated[SearchClientFactory, Depends(get_search_clients)]
