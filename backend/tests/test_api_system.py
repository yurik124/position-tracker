"""Тесты служебных маршрутов /health и /version."""

from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX, APP_NAME
from app.core.version import __version__


def test_health_ok(client: TestClient) -> None:
    response = client.get(f"{API_V1_PREFIX}/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_version(client: TestClient) -> None:
    response = client.get(f"{API_V1_PREFIX}/version")

    assert response.status_code == 200
    assert response.json() == {"name": APP_NAME, "version": __version__}


def test_openapi_available(client: TestClient) -> None:
    response = client.get(f"{API_V1_PREFIX}/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["version"] == __version__
