"""Тесты сервиса регионов: срок жизни кэша, нормализация строки."""

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.http import ParamValue
from app.clients.search_engine import SearchEngine
from app.core.config import Settings
from app.core.constants import JSONSEO_TIMEOUT_SECONDS, REGION_CACHE_TTL_DAYS
from app.core.exceptions import AppError
from app.db.session import create_engine, create_session_factory
from app.services.regions import normalize_region_query, search_regions

START = datetime(2026, 11, 1, 12, 0, tzinfo=UTC)


class CountingRegions:
    """jsonseo без сети: на каждый вызов отдаёт регион с новым названием."""

    def __init__(self) -> None:
        self.calls = 0

    async def request(
        self,
        path: str,  # noqa: ARG002
        params: Mapping[str, ParamValue],  # noqa: ARG002
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,  # noqa: ARG002
    ) -> dict[str, Any]:
        self.calls += 1
        return {"regions": [{"id": 213, "name": f"Москва {self.calls}"}]}


async def test_cache_expires(migrated_settings: Settings) -> None:
    engine = create_engine(migrated_settings)
    session_factory = create_session_factory(engine)
    fake = CountingRegions()
    client = JsonSeoClient(fake)
    ttl = timedelta(days=REGION_CACHE_TTL_DAYS)
    try:
        async with session_factory() as session:
            first = await search_regions(session, client, SearchEngine.YANDEX, "Москва", now=START)
            fresh = await search_regions(
                session, client, SearchEngine.YANDEX, "москва", now=START + ttl - timedelta(1)
            )
            stale = await search_regions(
                session, client, SearchEngine.YANDEX, "москва", now=START + ttl
            )
            again = await search_regions(
                session, client, SearchEngine.YANDEX, "москва", now=START + ttl
            )
    finally:
        await engine.dispose()

    assert (first.cached, fresh.cached, stale.cached, again.cached) == (False, True, False, True)
    assert fake.calls == 2
    assert fresh.regions[0].name == "Москва 1"
    assert stale.regions[0].name == "Москва 2"
    assert again.fetched_at == START + ttl


@pytest.mark.parametrize(
    ("name", "query"),
    [("  Москва ", "москва"), ("Нижний   Новгород", "нижний новгород"), ("Орёл", "орел")],
)
def test_normalize(name: str, query: str) -> None:
    assert normalize_region_query(name) == query


@pytest.mark.parametrize("name", ["", " ", "м"])
def test_normalize_too_short(name: str) -> None:
    with pytest.raises(AppError) as info:
        normalize_region_query(name)
    assert info.value.status_code == 422
