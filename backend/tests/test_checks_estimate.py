"""Тесты планирования и оценки стоимости проверки."""

from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine as create_sync_engine

from app.core.constants import API_V1_PREFIX, SECRET_JSONSEO_API_KEY
from app.core.secrets import MemoryBackend
from app.db.types import MoneyType

PROJECTS = f"{API_V1_PREFIX}/projects"
FEATURES = f"{API_V1_PREFIX}/features"
JsonSeoResponses = dict[str, dict[str, Any] | Exception]


def test_money_type_roundtrip() -> None:
    money = MoneyType()
    dialect = create_sync_engine("sqlite://").dialect

    stored = money.process_bind_param(Decimal("0.034"), dialect)

    assert stored == "0.034"
    assert money.process_result_value(stored, dialect) == Decimal("0.034")
    assert money.process_bind_param(None, dialect) is None


def _setup(client: TestClient) -> tuple[int, int, int]:
    project_id: int = client.post(PROJECTS, json={"name": "Сайт", "domain": "example.ru"}).json()[
        "id"
    ]
    profiles: list[int] = []
    for device, depth in (("desktop", 10), ("mobile", 2)):
        response = client.post(
            f"{PROJECTS}/{project_id}/profiles",
            json={
                "engine": "yandex",
                "device": device,
                "region_id": 213,
                "region_name": "Москва",
                "depth_pages": depth,
            },
        )
        profiles.append(response.json()["id"])
    client.post(f"{PROJECTS}/{project_id}/queries", json={"texts": ["a", "b", "c"]})
    return project_id, profiles[0], profiles[1]


def _estimate(client: TestClient, project_id: int, **target: object) -> dict[str, Any]:
    response = client.post(f"{PROJECTS}/{project_id}/checks/estimate", json=target)
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


@pytest.fixture
def with_balance(secret_backend: MemoryBackend, jsonseo_responses: JsonSeoResponses) -> None:
    secret_backend.set(SECRET_JSONSEO_API_KEY, "key")
    jsonseo_responses["/balance"] = {"balance": 1.0, "currency": "RUB"}


@pytest.mark.usefixtures("with_balance")
class TestEstimate:
    def test_all_queries_all_profiles(self, client: TestClient) -> None:
        project_id, desktop, mobile = _setup(client)

        result = _estimate(client, project_id)

        assert result["tasks"] == 6
        assert result["queries"] == 3
        # Позиции: от 1 страницы на задачу до глубины профиля.
        assert Decimal(result["positions"]["low"]) == Decimal("0.06")
        assert Decimal(result["positions"]["high"]) == Decimal("0.36")  # 3×10 + 3×2 страниц
        # ИИ-ответы и реклама включены по умолчанию: от 0.
        assert Decimal(result["ai_answers"]["high"]) == Decimal("0.06")
        assert Decimal(result["ads"]["high"]) == Decimal("0.072")  # 36 страниц × 0,002
        assert Decimal(result["total"]["high"]) == Decimal("0.492")
        assert Decimal(result["balance"]) == Decimal(1)
        assert result["affordable"] is True
        assert [p["profile_id"] for p in result["profiles"]] == [desktop, mobile]

    def test_disabled_modules_not_counted(self, client: TestClient) -> None:
        project_id, desktop, _ = _setup(client)
        client.put(f"{FEATURES}/project/{project_id}/ai_answers", json={"enabled": False})
        client.put(f"{FEATURES}/profile/{desktop}/ads", json={"enabled": False})

        result = _estimate(client, project_id)

        assert Decimal(result["ai_answers"]["high"]) == 0
        assert Decimal(result["ads"]["high"]) == Decimal("0.012")  # только мобильный: 6 страниц
        by_id = {p["profile_id"]: p for p in result["profiles"]}
        assert by_id[desktop]["ads"] is False
        assert by_id[desktop]["ai"] is False

    def test_selected_queries_and_profiles(self, client: TestClient) -> None:
        project_id, _, mobile = _setup(client)
        items = client.get(f"{PROJECTS}/{project_id}/queries").json()["items"]

        result = _estimate(client, project_id, query_ids=[items[0]["id"]], profile_ids=[mobile])

        assert result["tasks"] == 1
        assert Decimal(result["positions"]["high"]) == Decimal("0.02")

    def test_only_linked_profiles(self, client: TestClient) -> None:
        project_id, desktop, _ = _setup(client)
        client.post(
            f"{PROJECTS}/{project_id}/queries", json={"texts": ["d"], "profile_ids": [desktop]}
        )

        assert _estimate(client, project_id)["tasks"] == 7

    def test_not_affordable(self, client: TestClient, jsonseo_responses: JsonSeoResponses) -> None:
        project_id, _, _ = _setup(client)
        jsonseo_responses["/balance"] = {"balance": 0.1, "currency": "RUB"}

        assert _estimate(client, project_id)["affordable"] is False


def test_estimate_without_key(client: TestClient) -> None:
    project_id, _, _ = _setup(client)

    result = _estimate(client, project_id)

    assert result["balance"] is None
    assert result["affordable"] is None
    assert result["balance_error"]
    assert result["tasks"] == 6
