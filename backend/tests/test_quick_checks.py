"""Тесты быстрой проверки: оценка, выполнение, просмотр выдачи, история."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX, SECRET_JSONSEO_API_KEY
from app.core.secrets import MemoryBackend

PROJECTS = f"{API_V1_PREFIX}/projects"
JsonSeoResponses = dict[str, dict[str, Any] | Exception]
FixtureLoader = Callable[..., dict[str, Any]]

PARAMS = {
    "text": "купить ноутбук",
    "engine": "yandex",
    "device": "desktop",
    "region_id": 213,
    "region_name": "Москва",
    "depth_pages": 1,
    "ai": True,
    "ads": True,
}


@pytest.fixture
def api(
    client: TestClient,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
    jsonseo_fixture: FixtureLoader,
) -> TestClient:
    """Клиент API с ключом, балансом 10 ₽ и выдачей из фикстуры."""
    secret_backend.set(SECRET_JSONSEO_API_KEY, "key")
    jsonseo_responses["/balance"] = {"balance": 10, "currency": "RUB"}
    jsonseo_responses["/yandex"] = jsonseo_fixture("yandex_all_ai_ads")
    return client


@pytest.fixture
def project_id(api: TestClient) -> int:
    response = api.post(PROJECTS, json={"name": "Сайт", "domain": "my-site.example"})
    value: int = response.json()["id"]
    return value


def test_estimate(api: TestClient, project_id: int) -> None:
    response = api.post(f"{PROJECTS}/{project_id}/quick-checks/estimate", json=PARAMS)

    assert response.status_code == 200, response.text
    result = response.json()
    # 1 страница + ИИ-ответ + 1 страница с рекламой.
    assert Decimal(result["cost"]["low"]) == Decimal("0.01")
    assert Decimal(result["cost"]["high"]) == Decimal("0.022")
    assert result["affordable"] is True


def test_run_and_view(
    api: TestClient, project_id: int, jsonseo_calls: list[tuple[str, dict[str, str], str]]
) -> None:
    response = api.post(f"{PROJECTS}/{project_id}/quick-checks", json=PARAMS)

    assert response.status_code == 201, response.text
    result = response.json()
    assert result["organic_position"] == 2
    assert result["actual_position"] == 5
    assert Decimal(result["cost"]) == Decimal("0.022")
    assert result["tracked"] is False
    assert result["cited_in_ai"] is True
    site_cards = [card for card in result["cards"] if card["is_site"]]
    assert [card["actual_position"] for card in site_cards] == [5]
    assert {card["card_type"] for card in result["cards"]} >= {"organic", "ad", "ai"}
    assert any(source["is_site"] for source in result["ai_answer"]["sources"])
    assert result["advertisements"][0]["slot"] == 1
    (call,) = [params for path, params, _ in jsonseo_calls if path == "/yandex"]
    assert call["device"] == "desktop"
    assert call["ai"] == "1"

    # История и повторный просмотр — из сохранённого снимка.
    history = api.get(f"{PROJECTS}/{project_id}/quick-checks").json()
    assert [item["id"] for item in history] == [result["id"]]
    again = api.get(f"{API_V1_PREFIX}/quick-checks/{result['id']}").json()
    assert again["cards"] == result["cards"]
    assert again["ai_answer"] == result["ai_answer"]


def test_quick_check_not_in_positions(api: TestClient, project_id: int) -> None:
    api.post(f"{PROJECTS}/{project_id}/quick-checks", json=PARAMS)

    assert api.get(f"{PROJECTS}/{project_id}/positions").json() == []


def test_tracked_flag(api: TestClient, project_id: int) -> None:
    api.post(f"{PROJECTS}/{project_id}/queries", json={"texts": ["Купить  ноутбук"]})

    result = api.post(f"{PROJECTS}/{project_id}/quick-checks", json=PARAMS).json()

    assert result["tracked"] is True


def test_google_tablet_rejected(api: TestClient, project_id: int) -> None:
    params = {**PARAMS, "engine": "google", "device": "tablet"}

    response = api.post(f"{PROJECTS}/{project_id}/quick-checks/estimate", json=params)

    assert response.status_code == 422


def test_not_enough_money(
    api: TestClient, project_id: int, jsonseo_responses: JsonSeoResponses
) -> None:
    jsonseo_responses["/balance"] = {"balance": 0.01, "currency": "RUB"}

    response = api.post(f"{PROJECTS}/{project_id}/quick-checks", json=PARAMS)

    assert response.status_code == 402
    assert api.get(f"{PROJECTS}/{project_id}/quick-checks").json() == []


def test_unknown(api: TestClient) -> None:
    assert api.get(f"{API_V1_PREFIX}/quick-checks/999").status_code == 404
    assert api.post(f"{PROJECTS}/999/quick-checks/estimate", json=PARAMS).status_code == 404
