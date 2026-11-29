"""Тесты API: баланс, регионы с кэшем, ключ jsonseo (jsonseo подменён, keyring — в памяти)."""

from typing import Any

from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX, SECRET_JSONSEO_API_KEY
from app.core.exceptions import JsonSeoInsufficientFundsError, JsonSeoUnavailableError
from app.core.secrets import MemoryBackend

JsonSeoResponses = dict[str, dict[str, Any] | Exception]
JsonSeoCalls = list[tuple[str, dict[str, str], str]]

GOOD_KEY = "good-key-1234567890"
BALANCE = {"balance": 61.76, "currency": "RUB"}
YANDEX_REGIONS = {
    "name": "москва",
    "regions": [
        {"id": 213, "name": "Москва", "subname": "Москва и Московская область, Россия"},
        {"id": 1, "name": "Москва и Московская область", "subname": "Россия"},
    ],
}
GOOGLE_REGIONS = {
    "regions": [
        {
            "id": 1011969,
            "name": "Москва",
            "type_name": "Город",
            "canonical_name": "Moscow,Moscow,Russia",
            "uule": "w+CAIQICIGTW9zY293",
        }
    ]
}


def url(path: str) -> str:
    return f"{API_V1_PREFIX}{path}"


# --- Ключ API ---


def test_key_not_configured(client: TestClient) -> None:
    response = client.get(url("/settings/jsonseo-key"))
    assert response.status_code == 200
    assert response.json() == {"configured": False, "source": None, "masked": None}


def test_save_key_checks_balance_and_stores(
    client: TestClient,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
    jsonseo_calls: JsonSeoCalls,
) -> None:
    jsonseo_responses["/balance"] = BALANCE

    response = client.put(url("/settings/jsonseo-key"), json={"key": f"  {GOOD_KEY} "})

    assert response.status_code == 200
    body = response.json()
    assert body["configured"] is True
    assert body["source"] == "keyring"
    assert body["masked"] == "good…7890"
    assert body["balance"] == {"balance": "61.76", "currency": "RUB"}
    assert secret_backend.values == {SECRET_JSONSEO_API_KEY: GOOD_KEY}
    assert jsonseo_calls == [("/balance", {}, GOOD_KEY)]
    assert GOOD_KEY not in response.text


def test_bad_key_not_saved(client: TestClient, secret_backend: MemoryBackend) -> None:
    response = client.put(url("/settings/jsonseo-key"), json={"key": "bad-key-123456"})

    assert response.status_code == 400
    assert "Ключ API jsonseo" in response.json()["detail"]
    assert secret_backend.values == {}


def test_empty_key_rejected(client: TestClient) -> None:
    assert client.put(url("/settings/jsonseo-key"), json={"key": ""}).status_code == 422


def test_delete_key(client: TestClient, secret_backend: MemoryBackend) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, GOOD_KEY)
    assert client.get(url("/settings/jsonseo-key")).json()["configured"] is True

    response = client.delete(url("/settings/jsonseo-key"))

    assert response.status_code == 200
    assert response.json()["configured"] is False
    assert secret_backend.values == {}


# --- Баланс ---


def test_balance_without_key(client: TestClient, jsonseo_calls: JsonSeoCalls) -> None:
    response = client.get(url("/jsonseo/balance"))
    assert response.status_code == 400
    assert "не задан" in response.json()["detail"]
    assert jsonseo_calls == []


def test_balance(
    client: TestClient, secret_backend: MemoryBackend, jsonseo_responses: JsonSeoResponses
) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, GOOD_KEY)
    jsonseo_responses["/balance"] = BALANCE

    response = client.get(url("/jsonseo/balance"))

    assert response.status_code == 200
    assert response.json() == {"balance": "61.76", "currency": "RUB"}


def test_jsonseo_errors_mapped(
    client: TestClient, secret_backend: MemoryBackend, jsonseo_responses: JsonSeoResponses
) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, GOOD_KEY)
    jsonseo_responses["/balance"] = JsonSeoInsufficientFundsError("Нет денег", upstream_status=402)
    assert client.get(url("/jsonseo/balance")).status_code == 402

    jsonseo_responses["/balance"] = JsonSeoUnavailableError("Недоступен", upstream_status=503)
    response = client.get(url("/jsonseo/balance"))
    assert response.status_code == 503
    assert response.json() == {"detail": "Недоступен"}


# --- Регионы ---


def test_yandex_regions_cached(
    client: TestClient,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
    jsonseo_calls: JsonSeoCalls,
) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, GOOD_KEY)
    jsonseo_responses["/yandex/regions"] = YANDEX_REGIONS

    first = client.get(url("/jsonseo/regions"), params={"engine": "yandex", "name": " Москва "})
    second = client.get(url("/jsonseo/regions"), params={"engine": "yandex", "name": "МОСКВА"})

    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert first.json()["query"] == "москва"
    assert first.json()["regions"][0] == {
        "id": 213,
        "name": "Москва",
        "description": "Москва и Московская область, Россия",
        "type_name": None,
        "uule": None,
    }
    assert second.json()["cached"] is True
    assert second.json()["regions"] == first.json()["regions"]
    assert [call[0] for call in jsonseo_calls] == ["/yandex/regions"]
    assert jsonseo_calls[0][1] == {"name": "москва", "lang": "ru"}


def test_google_regions_separate_cache(
    client: TestClient,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
    jsonseo_calls: JsonSeoCalls,
) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, GOOD_KEY)
    jsonseo_responses["/yandex/regions"] = YANDEX_REGIONS
    jsonseo_responses["/google/regions"] = GOOGLE_REGIONS

    client.get(url("/jsonseo/regions"), params={"engine": "yandex", "name": "москва"})
    response = client.get(url("/jsonseo/regions"), params={"engine": "google", "name": "москва"})

    assert response.json()["cached"] is False
    region = response.json()["regions"][0]
    assert region["uule"] == "w+CAIQICIGTW9zY293"
    assert region["description"] == "Moscow,Moscow,Russia"
    assert len(jsonseo_calls) == 2


def test_regions_validation(client: TestClient) -> None:
    short = client.get(url("/jsonseo/regions"), params={"engine": "yandex", "name": "м"})
    unknown = client.get(url("/jsonseo/regions"), params={"engine": "bing", "name": "москва"})
    assert short.status_code == 422
    assert unknown.status_code == 422


def test_regions_spaces_only_rejected(client: TestClient) -> None:
    response = client.get(url("/jsonseo/regions"), params={"engine": "yandex", "name": "   "})
    assert response.status_code == 422
    assert "не меньше" in response.json()["detail"]
