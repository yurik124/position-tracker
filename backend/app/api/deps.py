"""Общие зависимости маршрутов API.

Объекты с состоянием (хранилище секретов, клиент jsonseo) создаются при запуске
приложения и лежат в ``app.state`` — в тестах их легко подменить.
"""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.core.secrets import SecretStore
from app.db.session import get_session
from app.services.account import JsonSeoClientFactory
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


def get_import_store(request: Request) -> ImportStore:
    """Разобранные файлы импорта, ожидающие подтверждения."""
    store: ImportStore = request.app.state.import_store
    return store


SecretStoreDep = Annotated[SecretStore, Depends(get_secret_store)]
JsonSeoClientDep = Annotated[JsonSeoClient, Depends(get_jsonseo_client)]
JsonSeoClientFactoryDep = Annotated[JsonSeoClientFactory, Depends(get_jsonseo_client_factory)]
ImportStoreDep = Annotated[ImportStore, Depends(get_import_store)]
