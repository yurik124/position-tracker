"""Тесты нормализации доменов проекта и названий профилей."""

import pytest

from app.clients.search_engine import Device, SearchEngine
from app.core.exceptions import InvalidInputError
from app.services.profiles import profile_title, unsupported_device_message
from app.services.projects import normalize_domain, normalize_mirrors


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("example.ru", "example.ru"),
        ("  Example.RU  ", "example.ru"),
        ("https://www.example.ru/catalog/?a=1", "example.ru"),
        ("www.shop.example.ru", "shop.example.ru"),
        ("пример.рф", "xn--e1afmkfd.xn--p1ai"),
        ("https://Пример.РФ/", "xn--e1afmkfd.xn--p1ai"),
        ("example.ru:8080", "example.ru"),
    ],
)
def test_normalize_domain(raw: str, expected: str) -> None:
    assert normalize_domain(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", "localhost", "не домен", "-bad.ru", "ex ample.ru"])
def test_normalize_domain_rejects(raw: str) -> None:
    with pytest.raises(InvalidInputError):
        normalize_domain(raw)


def test_normalize_mirrors() -> None:
    mirrors = ["example.com", "www.example.com", "", "example.ru", "https://пример.рф"]

    assert normalize_mirrors(mirrors, "example.ru") == ["example.com", "xn--e1afmkfd.xn--p1ai"]


def test_profile_title() -> None:
    assert profile_title(SearchEngine.YANDEX, Device.DESKTOP, " Москва ") == "Яндекс · ПК · Москва"
    assert profile_title(SearchEngine.GOOGLE, Device.MOBILE, "Россия") == (
        "Google · Мобильные · Россия"
    )


def test_unsupported_device() -> None:
    assert unsupported_device_message(SearchEngine.YANDEX, Device.TABLET) is None
    assert unsupported_device_message(SearchEngine.GOOGLE, Device.TABLET) is not None
