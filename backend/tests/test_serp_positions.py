"""Тесты поиска сайта в выдаче."""

from collections.abc import Callable
from typing import Any

import pytest

from app.clients.jsonseo.engines import to_serp_page
from app.clients.jsonseo.schemas import SearchResponse
from app.clients.search_engine import Device, SearchEngine, SearchRequest, SerpPage
from app.services.serp.positions import SiteMatcher, find_site, normalize_host

Loader = Callable[..., dict[str, Any]]


def load_page(loader: Loader, name: str) -> SerpPage:
    response = SearchResponse.model_validate(loader(name))
    request = SearchRequest(text="q", region=213, device=Device.DESKTOP)
    return to_serp_page(SearchEngine.YANDEX, request, response)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Example.COM", "example.com"),
        ("www.example.com", "example.com"),
        ("https://www.Example.com:8443/path?q=1", "example.com"),
        ("example.com/page", "example.com"),
        ("example.com.", "example.com"),
        ("сайт.рф", "xn--80aswg.xn--p1ai"),
        ("https://www.сайт.рф/", "xn--80aswg.xn--p1ai"),
        ("", ""),
    ],
)
def test_normalize_host(value: str, expected: str) -> None:
    assert normalize_host(value) == expected


def test_matcher_subdomains_and_mirrors() -> None:
    site = SiteMatcher.create("www.my-site.example", mirrors=["old-site.example"])

    assert site.matches("my-site.example")
    assert site.matches("https://m.my-site.example/x")
    assert site.matches("old-site.example")
    assert not site.matches("not-my-site.example")  # суффикс без точки — чужой сайт
    assert not site.matches(None)


def test_matcher_without_subdomains() -> None:
    site = SiteMatcher.create("my-site.example", include_subdomains=False)
    assert site.matches("www.my-site.example")
    assert not site.matches("m.my-site.example")


def test_matcher_requires_domain() -> None:
    with pytest.raises(ValueError, match="домен"):
        SiteMatcher.create("  ")


def test_find_site_positions(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_all_ai_ads")

    result = find_site(page, SiteMatcher.create("my-site.example"))

    assert result.found
    assert result.organic_position == 2
    assert result.actual_position == 5
    assert result.url == "https://www.my-site.example/notebooks/"
    assert [card.url for card in result.site_cards] == [
        "https://www.my-site.example/notebooks/",
        "https://m.my-site.example/sale/",
    ]
    assert result.cited_in_ai
    assert result.ai_source_urls == ("https://www.my-site.example/notebooks/",)
    assert not result.has_ads


def test_find_site_in_ads(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_all_ai_ads")

    result = find_site(page, SiteMatcher.create("ads-shop.example"))

    assert not result.found
    assert result.organic_position is None
    assert result.actual_position is None
    assert result.site_cards == ()
    assert result.has_ads
    assert not result.cited_in_ai


def test_find_site_without_subdomains(jsonseo_fixture: Loader) -> None:
    page = load_page(jsonseo_fixture, "yandex_all_ai_ads")
    result = find_site(page, SiteMatcher.create("my-site.example", include_subdomains=False))
    assert len(result.site_cards) == 1
