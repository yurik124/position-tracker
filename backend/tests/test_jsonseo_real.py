"""Тесты на реальных ответах jsonseo (сняты scripts/capture_fixtures.py 29.11.2026).

Файл фикстуры: ``{"request": {...}, "response": {...}}``.
Проверяем, что схемы принимают настоящие ответы и что позиции и стоимость
считаются так, как списал jsonseo.
"""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest

from app.clients.jsonseo.engines import to_serp_page
from app.clients.jsonseo.schemas import (
    FrequencyResponse,
    GoogleRegionsResponse,
    GraphResponse,
    SearchResponse,
    SuggestResponse,
    WordstatResponse,
    YandexRegionsResponse,
)
from app.clients.search_engine import (
    CardType,
    Device,
    SearchEngine,
    SearchRequest,
    SerpPage,
)
from app.core.constants import JSONSEO_PRICE_WORDSTAT
from app.services.checks.cost import actual_serp_cost
from app.services.serp.positions import SiteMatcher, find_site

Loader = Callable[..., dict[str, Any]]

SERP_FIXTURES = {
    "yandex_desktop_p2_ai_ads": SearchEngine.YANDEX,
    "yandex_desktop_p1_ai": SearchEngine.YANDEX,
    "yandex_mobile_p1": SearchEngine.YANDEX,
    "yandex_break_domain": SearchEngine.YANDEX,
    "google_desktop_p2_ai_ads": SearchEngine.GOOGLE,
    "google_mobile_p1": SearchEngine.GOOGLE,
}
# Платные запросы скрипта, кроме выдачи (подсказки ×2, Вордстат, частотность ×3, динамика).
OTHER_PAID_FIXTURES = (
    "yandex_suggest",
    "google_suggest",
    "wordstat",
    "frequency_base",
    "frequency_phrase",
    "frequency_syntax_error",
    "graph_month",
)


def load_page(loader: Loader, name: str) -> SerpPage:
    """Выдача из реальной фикстуры с запросом, восстановленным из её параметров."""
    data = loader(name, kind="real")
    params = data["request"]
    request = SearchRequest(
        text=params["text"],
        region=params.get("region"),
        device=Device(params["device"]),
        pages=params["pages"],
        ai=params["ai"],
        ads=params["ads"],
        break_domain=params.get("break_domain"),
    )
    response = SearchResponse.model_validate(data["response"])
    return to_serp_page(SERP_FIXTURES[name], request, response)


@pytest.mark.parametrize("name", list(SERP_FIXTURES))
def test_serp_responses_parse(jsonseo_fixture: Loader, name: str) -> None:
    page = load_page(jsonseo_fixture, name)
    assert page.organic
    assert all(card.url for card in page.organic)
    assert [card.actual_position for card in page.cards] == list(range(1, len(page.cards) + 1))


def test_yandex_desktop_two_pages_with_ads(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_desktop_p2_ai_ads")

    assert page.pages_paid == 2
    assert len(page.organic) == 20
    assert page.ai_answer is None  # ai=1 с pages=2 принят, но ответа Яндекс не дал
    assert [(ad.page, ad.slot) for ad in page.ads] == [(0, 1), (0, 2), (0, 3), (1, 4)]
    assert page.pages_with_ads == 2
    ad_cards = [card for card in page.cards if card.card_type is CardType.AD]
    assert [card.slot for card in ad_cards] == [1, 2, 3, 4]
    assert actual_serp_cost(page) == Decimal("0.024")  # 2 страницы + реклама на 2 страницах


def test_yandex_site_positions(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_desktop_p2_ai_ads")

    dns = find_site(page, SiteMatcher.create("dns-shop.ru"))
    assert dns.organic_position == 3
    assert dns.actual_position is not None
    assert dns.actual_position > dns.organic_position  # выше есть колдунщик

    regard = find_site(page, SiteMatcher.create("regard.ru"))
    assert regard.organic_position == 9
    assert len(regard.site_cards) == 2  # две страницы сайта в выдаче

    assert not find_site(page, SiteMatcher.create("not-in-serp.example")).found


def test_yandex_break_domain(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_break_domain")

    assert page.break_domain_hit
    assert page.pages_paid == 1  # из 3 запрошенных — остановились на первой
    assert find_site(page, SiteMatcher.create("dns-shop.ru")).found
    assert actual_serp_cost(page) == Decimal("0.01")


def test_google_ai_answer(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "google_desktop_p2_ai_ads")

    assert page.cards[0].card_type is CardType.AI
    assert page.ai_answer is not None
    assert len(page.ai_answer.sources) == 9
    assert page.ads == ()
    dns = find_site(page, SiteMatcher.create("www.dns-shop.ru"))
    assert dns.cited_in_ai
    assert actual_serp_cost(page) == Decimal("0.03")  # 2 страницы + ИИ-ответ


def test_mobile_blocks(jsonseo_fixture: Loader) -> None:
    google = load_page(jsonseo_fixture, "google_mobile_p1")
    assert any(card.name == "places" for card in google.cards)
    yandex = load_page(jsonseo_fixture, "yandex_mobile_p1")
    assert sum(card.card_type is CardType.AD for card in yandex.cards) == 6


def test_actual_cost_matches_balance(jsonseo_fixture: Loader) -> None:
    serp = sum((actual_serp_cost(load_page(jsonseo_fixture, n)) for n in SERP_FIXTURES), Decimal(0))
    other = len(OTHER_PAID_FIXTURES) * JSONSEO_PRICE_WORDSTAT
    spent = Decimal(jsonseo_fixture("_summary", kind="real")["spent"])

    assert serp + other == Decimal("0.164")
    assert abs(spent - (serp + other)) <= Decimal("0.01")  # баланс показан до копеек


def test_regions(jsonseo_fixture: Loader) -> None:
    yandex = YandexRegionsResponse.model_validate(
        jsonseo_fixture("yandex_regions", kind="real")["response"]
    )
    google = GoogleRegionsResponse.model_validate(
        jsonseo_fixture("google_regions", kind="real")["response"]
    )
    assert 213 in {region.id for region in yandex.regions}
    assert 1011969 in {region.id for region in google.regions}
    assert all(region.uule for region in google.regions)


@pytest.mark.parametrize("name", ["yandex_suggest", "google_suggest"])
def test_suggest(jsonseo_fixture: Loader, name: str) -> None:
    response = SuggestResponse.model_validate(jsonseo_fixture(name, kind="real")["response"])
    assert "купить ноутбук в москве" in response.results


def test_wordstat_and_frequency(jsonseo_fixture: Loader) -> None:
    lists = WordstatResponse.model_validate(jsonseo_fixture("wordstat", kind="real")["response"])
    assert lists.results.popular
    assert lists.results.associations

    base = FrequencyResponse.model_validate(
        jsonseo_fixture("frequency_base", kind="real")["response"]
    )
    phrase = FrequencyResponse.model_validate(
        jsonseo_fixture("frequency_phrase", kind="real")["response"]
    )
    assert base.results.total_value == 80_970
    assert phrase.results.total_value == 7_780
    assert phrase.results.total_value < base.results.total_value


def test_frequency_syntax_error(jsonseo_fixture: Loader) -> None:
    response = FrequencyResponse.model_validate(
        jsonseo_fixture("frequency_syntax_error", kind="real")["response"]
    )
    assert response.results.total_value == 0
    assert response.error is not None
    assert "оплачен" in response.error


def test_graph(jsonseo_fixture: Loader) -> None:
    response = GraphResponse.model_validate(jsonseo_fixture("graph_month", kind="real")["response"])
    graph = response.results.graph
    assert graph[0].date == "2018-01-01"
    assert all(point.absolute >= 0 for point in graph)


def test_invalid_params_message(jsonseo_fixture: Loader) -> None:
    error = jsonseo_fixture("error_422_pages.error", kind="real")
    assert error["status"] == 422
    assert "от 1 до 20" in error["message"]
