"""Тесты перевода ответа jsonseo в общую модель выдачи (YandexClient, GoogleClient)."""

from collections.abc import Callable, Mapping
from typing import Any

import pytest
from pydantic import ValidationError

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.engines import GoogleClient, YandexClient, to_serp_page
from app.clients.jsonseo.http import ParamValue, encode_params
from app.clients.jsonseo.schemas import SearchResponse
from app.clients.search_engine import (
    CardType,
    Device,
    SearchEngine,
    SearchEngineClient,
    SearchRequest,
)
from app.core.constants import JSONSEO_TIMEOUT_SECONDS

Loader = Callable[..., dict[str, Any]]
REQUEST = SearchRequest(text="купить ноутбук", region=213, device=Device.DESKTOP)


class StubTransport:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.sent: list[tuple[str, dict[str, str]]] = []

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,  # noqa: ARG002
    ) -> dict[str, Any]:
        self.sent.append((path, encode_params(params)))
        return self.response


def test_cards_numbered(jsonseo_fixture: Loader) -> None:
    response = SearchResponse.model_validate(jsonseo_fixture("yandex_all_ai_ads"))
    page = to_serp_page(SearchEngine.YANDEX, REQUEST, response)

    assert [(c.actual_position, c.organic_position, c.card_type) for c in page.cards] == [
        (1, None, CardType.AD),
        (2, None, CardType.AI),
        (3, 1, CardType.ORGANIC),
        (4, None, CardType.BLOCK),
        (5, 2, CardType.ORGANIC),
        (6, 3, CardType.ORGANIC),
        (7, 4, CardType.ORGANIC),
    ]
    assert len(page.organic) == 4
    assert page.cards[4].extra == {"rating": 4.8}
    assert page.cards[2].extra == {"breadcrumbs": ["market.example", "Ноутбуки"]}
    assert page.cards[0].slot == "premium"


def test_ai_answer_and_ads(jsonseo_fixture: Loader) -> None:
    response = SearchResponse.model_validate(jsonseo_fixture("yandex_all_ai_ads"))
    page = to_serp_page(SearchEngine.YANDEX, REQUEST, response)

    assert page.ai_answer is not None
    assert [s.domain for s in page.ai_answer.sources] == ["my-site.example", "shop.example"]
    assert page.ai_answer.follow_ups == ("Какой ноутбук выбрать для работы?",)
    assert len(page.ads) == 1
    assert page.ads[0].extra["sitelinks"][0]["title"] == "Игровые"
    assert page.pages_with_ads == 1
    assert page.pages_paid == 1
    assert page.raw["aiAnswer"]["markdown"].startswith("Ноутбук")


def test_empty_ai_answer_is_none() -> None:
    response = SearchResponse.model_validate({"results": [], "aiAnswer": {"markdown": ""}})
    page = to_serp_page(SearchEngine.YANDEX, REQUEST, response)
    assert page.ai_answer is None
    assert page.cards == ()
    assert page.pages_with_ads == 0


def test_organic_only_without_all(jsonseo_fixture: Loader) -> None:
    response = SearchResponse.model_validate(jsonseo_fixture("google_organic"))
    page = to_serp_page(SearchEngine.GOOGLE, REQUEST, response)

    assert [(c.actual_position, c.organic_position) for c in page.cards] == [(1, 1), (2, 2)]
    assert page.exhausted is True
    assert page.cards[1].extra == {"date": "2026-11-01"}


async def test_yandex_client(jsonseo_fixture: Loader) -> None:
    transport = StubTransport(jsonseo_fixture("yandex_all_ai_ads"))
    engine: SearchEngineClient = YandexClient(JsonSeoClient(transport))
    request = SearchRequest(
        text="q", region=213, device=Device.TABLET, pages=2, ai=True, ads=True, zone="ru"
    )

    page = await engine.search(request)

    assert page.engine is SearchEngine.YANDEX
    assert page.request is request
    path, sent = transport.sent[0]
    assert path == "/yandex"
    assert sent == {
        "text": "q",
        "region": "213",
        "device": "tablet",
        "pages": "2",
        "ai": "1",
        "ads": "1",
        "all": "1",
        "zone": "ru",
    }


async def test_yandex_requires_region(jsonseo_fixture: Loader) -> None:
    engine = YandexClient(JsonSeoClient(StubTransport(jsonseo_fixture("google_organic"))))
    with pytest.raises(ValueError, match="регион"):
        await engine.search(SearchRequest(text="q", region=None, device=Device.MOBILE))


async def test_google_client(jsonseo_fixture: Loader) -> None:
    transport = StubTransport(jsonseo_fixture("google_organic"))
    engine: SearchEngineClient = GoogleClient(JsonSeoClient(transport))
    request = SearchRequest(
        text="q", region=None, device=Device.MOBILE, language="ru", country="ru", uule="w+X"
    )

    page = await engine.search(request)

    assert page.engine is SearchEngine.GOOGLE
    path, sent = transport.sent[0]
    assert path == "/google"
    assert sent["hl"] == "ru"
    assert sent["gl"] == "ru"
    assert sent["uule"] == "w+X"
    assert "region" not in sent


async def test_google_rejects_tablet(jsonseo_fixture: Loader) -> None:
    engine = GoogleClient(JsonSeoClient(StubTransport(jsonseo_fixture("google_organic"))))
    with pytest.raises(ValidationError):
        await engine.search(SearchRequest(text="q", region=None, device=Device.TABLET))
