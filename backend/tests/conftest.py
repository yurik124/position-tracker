"""Общие фикстуры тестов: временная папка данных, миграции, клиент API."""

import json
from collections.abc import AsyncIterator, Callable, Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.http import ApiKeyProvider, ParamValue, encode_params
from app.core.config import Settings
from app.core.constants import JSONSEO_TIMEOUT_SECONDS
from app.core.exceptions import JsonSeoAuthError
from app.core.secrets import MemoryBackend, SecretStore
from app.db.migrate import upgrade_database
from app.db.session import create_engine, create_session_factory
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    """Настройки с временными папками данных и логов (настоящая БД не трогается)."""
    return Settings(data_dir=tmp_path / "data", logs_dir=tmp_path / "logs")


@pytest.fixture
def migrated_settings(settings: Settings) -> Settings:
    """Настройки с уже применёнными миграциями."""
    upgrade_database(settings)
    return settings


@pytest.fixture
async def db_session(migrated_settings: Settings) -> AsyncIterator[AsyncSession]:
    """Сессия БД с применёнными миграциями (внешние ключи включены)."""
    engine = create_engine(migrated_settings)
    try:
        async with create_session_factory(engine)() as session:
            yield session
    finally:
        await engine.dispose()


# Ответы подменённого jsonseo: путь → тело ответа или исключение.
JsonSeoResponses = dict[str, dict[str, Any] | Exception]
# Вызовы подменённого jsonseo: (путь, параметры, ключ).
JsonSeoCalls = list[tuple[str, dict[str, str], str]]
# Ключи, начинающиеся с этого префикса, jsonseo «не принимает» (403).
BAD_KEY_PREFIX = "bad"


class FakeJsonSeo:
    """jsonseo без сети: отдаёт заданные ответы и запоминает вызовы."""

    def __init__(
        self, api_key: ApiKeyProvider, responses: JsonSeoResponses, calls: JsonSeoCalls
    ) -> None:
        self.api_key = api_key
        self.responses = responses
        self.calls = calls

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,  # noqa: ARG002
    ) -> dict[str, Any]:
        key = self.api_key().get_secret_value()
        self.calls.append((path, encode_params(params), key))
        if key.startswith(BAD_KEY_PREFIX):
            raise JsonSeoAuthError("Ключ API jsonseo не передан или неверен.", upstream_status=403)
        item = self.responses[path]
        if isinstance(item, Exception):
            raise item
        return item


@pytest.fixture
def secret_backend() -> MemoryBackend:
    """Хранилище секретов в памяти (настоящий keyring в тестах не трогается)."""
    return MemoryBackend()


@pytest.fixture
def jsonseo_responses() -> JsonSeoResponses:
    """Ответы подменённого jsonseo; тест заполняет нужные пути."""
    return {}


@pytest.fixture
def jsonseo_calls() -> JsonSeoCalls:
    """Журнал вызовов подменённого jsonseo."""
    return []


@pytest.fixture
def client(
    migrated_settings: Settings,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
    jsonseo_calls: JsonSeoCalls,
) -> Iterator[TestClient]:
    """Клиент API; при входе выполняется запуск приложения (lifespan).

    Секреты — в памяти, jsonseo — подменён (без сети и денег).
    """

    def factory(api_key: ApiKeyProvider) -> JsonSeoClient:
        return JsonSeoClient(FakeJsonSeo(api_key, jsonseo_responses, jsonseo_calls))

    app = create_app(
        migrated_settings,
        secret_store=SecretStore(secret_backend),
        jsonseo_client_factory=factory,
    )
    with TestClient(app) as test_client:
        yield test_client


JSONSEO_FIXTURES_DIR = Path(__file__).parent / "fixtures" / "jsonseo"


@pytest.fixture
def jsonseo_fixture() -> Callable[..., dict[str, Any]]:
    """Загрузчик JSON-фикстур jsonseo: ``jsonseo_fixture("balance", kind="synthetic")``."""

    def load(name: str, kind: str = "synthetic") -> dict[str, Any]:
        path = JSONSEO_FIXTURES_DIR / kind / f"{name}.json"
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    return load
