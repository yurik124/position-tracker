"""Тесты методов клиента jsonseo на синтетических фикстурах (без сети)."""

from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from app.clients.jsonseo.client import (
    WORDSTAT_DEVICE_BY_DEVICE,
    GoogleSearchParams,
    JsonSeoClient,
    YandexSearchParams,
)
from app.clients.jsonseo.http import ParamValue, encode_params
from app.clients.jsonseo.schemas import (
    GraphType,
    SerpItem,
    WordstatDevice,
    WordstatKind,
)
from app.clients.search_engine import CardType, Device
from app.core.constants import JSONSEO_AI_TIMEOUT_SECONDS, JSONSEO_TIMEOUT_SECONDS
from app.core.exceptions import JsonSeoResponseError


class FakeTransport:
    """Отдаёт заданный ответ и запоминает вызовы (путь, параметры, таймаут)."""

    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.calls: list[tuple[str, dict[str, str], float]] = []

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        self.calls.append((path, encode_params(params), read_timeout))
        return self.response

    @property
    def last(self) -> tuple[str, dict[str, str], float]:
        return self.calls[-1]


ClientFactory = Callable[[str], tuple[JsonSeoClient, FakeTransport]]


@pytest.fixture
def make_client(jsonseo_fixture: Callable[..., dict[str, Any]]) -> ClientFactory:
    def factory(name: str) -> tuple[JsonSeoClient, FakeTransport]:
        transport = FakeTransport(jsonseo_fixture(name))
        return JsonSeoClient(transport), transport

    return factory


# --- Параметры выдачи ---


async def test_yandex_search_params_sent_explicitly(make_client: ClientFactory) -> None:
    client, transport = make_client("yandex_all_ai_ads")
    params = YandexSearchParams(
        text="купить ноутбук", region=213, device=Device.DESKTOP, pages=3, ads=True
    )

    await client.yandex_search(params)

    path, sent, timeout = transport.last
    assert path == "/yandex"
    assert sent == {
        "text": "купить ноутбук",
        "region": "213",
        "device": "desktop",
        "pages": "3",
        "ai": "0",
        "ads": "1",
        "all": "1",
    }
    assert timeout == JSONSEO_TIMEOUT_SECONDS


async def test_ai_uses_long_timeout(make_client: ClientFactory) -> None:
    client, transport = make_client("yandex_all_ai_ads")
    await client.yandex_search(
        YandexSearchParams(text="q", region=213, device=Device.MOBILE, ai=True)
    )
    assert transport.last[2] == JSONSEO_AI_TIMEOUT_SECONDS


async def test_google_search_params(make_client: ClientFactory) -> None:
    client, transport = make_client("google_organic")
    params = GoogleSearchParams(
        text="q", device=Device.MOBILE, region=1011969, hl="ru", break_domain="my-site.example"
    )

    await client.google_search(params)

    path, sent, _ = transport.last
    assert path == "/google"
    assert sent["region"] == "1011969"
    assert sent["hl"] == "ru"
    assert sent["break_domain"] == "my-site.example"
    assert "uule" not in sent
    assert "gl" not in sent


@pytest.mark.parametrize("pages", [0, 21])
def test_pages_out_of_range(pages: int) -> None:
    with pytest.raises(ValidationError):
        YandexSearchParams(text="q", region=213, device=Device.DESKTOP, pages=pages)


def test_google_rejects_tablet() -> None:
    with pytest.raises(ValidationError, match="планшет"):
        GoogleSearchParams(text="q", device=Device.TABLET)


def test_empty_text_rejected() -> None:
    with pytest.raises(ValidationError):
        YandexSearchParams(text="", region=213, device=Device.DESKTOP)


# --- Разбор выдачи ---


async def test_yandex_response_parsed(make_client: ClientFactory) -> None:
    client, _ = make_client("yandex_all_ai_ads")
    response = await client.yandex_search(
        YandexSearchParams(text="q", region=213, device=Device.DESKTOP)
    )

    assert response.pages == 1
    assert response.lr == 213
    assert response.found == 4_000_000
    assert [item.card_type for item in response.results] == [
        CardType.AD,
        CardType.AI,
        CardType.ORGANIC,
        CardType.BLOCK,
        CardType.ORGANIC,
        CardType.ORGANIC,
        CardType.ORGANIC,
    ]
    assert response.ai_answer is not None
    assert response.ai_answer.sources[0].domain == "my-site.example"
    assert response.ai_answer.follow_ups == ["Какой ноутбук выбрать для работы?"]
    assert response.ads is not None
    assert response.ads[0].display_url == "ads-shop.example"


async def test_extra_fields_preserved(make_client: ClientFactory) -> None:
    client, _ = make_client("yandex_all_ai_ads")
    response = await client.yandex_search(
        YandexSearchParams(text="q", region=213, device=Device.DESKTOP)
    )
    item = response.results[4]
    assert item.model_extra == {"rating": 4.8}
    assert item.model_dump(by_alias=True, exclude_none=True)["rating"] == 4.8


async def test_google_response_parsed(make_client: ClientFactory) -> None:
    client, _ = make_client("google_organic")
    response = await client.google_search(GoogleSearchParams(text="q", device=Device.DESKTOP))

    assert response.exhausted is True
    assert response.exhausted_reason == "no_next_link"
    assert response.ai_answer is None
    assert response.ads is None
    assert all(item.card_type is CardType.ORGANIC for item in response.results)


def test_unknown_card_type_is_block() -> None:
    assert SerpItem(type="новый-тип").card_type is CardType.BLOCK


async def test_unexpected_format_raises() -> None:
    client = JsonSeoClient(FakeTransport({"results": "не список"}))
    with pytest.raises(JsonSeoResponseError, match="неожиданный формат"):
        await client.yandex_search(YandexSearchParams(text="q", region=213, device=Device.MOBILE))


# --- Баланс, регионы, подсказки ---


async def test_balance_is_decimal(make_client: ClientFactory) -> None:
    client, transport = make_client("balance")
    balance = await client.balance()
    assert balance.balance == Decimal("123.45")
    assert balance.currency == "RUB"
    assert transport.last[:2] == ("/balance", {})


async def test_yandex_regions(make_client: ClientFactory) -> None:
    client, transport = make_client("yandex_regions")
    response = await client.yandex_regions("Москва")
    assert [region.id for region in response.regions] == [213, 1]
    assert transport.last[1] == {"name": "Москва", "lang": "ru"}


async def test_google_regions(make_client: ClientFactory) -> None:
    client, _ = make_client("google_regions")
    response = await client.google_regions("Москва")
    assert response.regions[0].uule == "w+CAIQICIGTW9zY293"


async def test_google_regions_results_list() -> None:
    body = {"results": [{"id": 1011969, "name": "Москва"}]}
    client = JsonSeoClient(FakeTransport(body))
    response = await client.google_regions("Москва")
    assert response.regions[0].id == 1011969


async def test_yandex_suggest(make_client: ClientFactory) -> None:
    client, transport = make_client("yandex_suggest")
    response = await client.yandex_suggest("купить ноутбук", region=213)
    assert response.results == ["купить ноутбук недорого", "купить ноутбук в москве"]
    assert transport.last[:2] == ("/yandex/suggest", {"text": "купить ноутбук", "region": "213"})


async def test_google_suggest(make_client: ClientFactory) -> None:
    client, transport = make_client("yandex_suggest")
    await client.google_suggest("q", hl="ru")
    assert transport.last[:2] == ("/google/suggest", {"text": "q", "hl": "ru"})


# --- Вордстат ---


async def test_wordstat_lists(make_client: ClientFactory) -> None:
    client, transport = make_client("wordstat")
    response = await client.wordstat("купить ноутбук")
    assert response.results.popular[1].value == 40_000
    assert response.results.associations[0].text == "ноутбук цена"
    assert transport.last[1] == {"text": "купить ноутбук", "kind": "base"}


async def test_frequency_params_and_value(make_client: ClientFactory) -> None:
    client, transport = make_client("frequency")
    response = await client.frequency(
        '"купить ноутбук"',
        kind=WordstatKind.PHRASE,
        regions=[213, 2],
        devices=[WordstatDevice.DESKTOP, WordstatDevice.PHONE],
    )
    assert response.results.total_value == 31_250
    assert response.error is None
    assert transport.last[1] == {
        "text": '"купить ноутбук"',
        "kind": "phrase",
        "region": "213,2",
        "device": "desktop,phone",
    }


async def test_frequency_syntax_error(make_client: ClientFactory) -> None:
    client, _ = make_client("frequency_error")
    response = await client.frequency("купить [ноутбук")
    assert response.results.total_value == 0
    assert response.error == "Ошибка в операторах запроса"


async def test_graph(make_client: ClientFactory) -> None:
    client, transport = make_client("graph")
    response = await client.graph("купить ноутбук", graph_type=GraphType.WEEK)
    assert [point.absolute for point in response.results.graph] == [210_000, 230_000]
    assert transport.last[1]["graph_type"] == "week"


def test_wordstat_device_mapping() -> None:
    assert WORDSTAT_DEVICE_BY_DEVICE[Device.MOBILE] is WordstatDevice.PHONE
    assert set(WORDSTAT_DEVICE_BY_DEVICE) == set(Device)
