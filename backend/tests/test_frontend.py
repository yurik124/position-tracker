"""Тесты раздачи собранного фронтенда."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.constants import API_V1_PREFIX
from app.main import create_app

INDEX_HTML = "<!doctype html><title>Позиции</title>"


@pytest.fixture
def dist_dir(tmp_path: Path) -> Path:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (dist / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("секрет", encoding="utf-8")
    return dist


@pytest.fixture
def frontend_client(migrated_settings: Settings, dist_dir: Path) -> Iterator[TestClient]:
    settings = migrated_settings.model_copy(update={"frontend_dist_dir": dist_dir})
    with TestClient(create_app(settings)) as client:
        yield client


def test_index_on_root(frontend_client: TestClient) -> None:
    response = frontend_client.get("/")

    assert response.status_code == 200
    assert "Позиции" in response.text


def test_spa_route_returns_index(frontend_client: TestClient) -> None:
    response = frontend_client.get("/queries")

    assert response.status_code == 200
    assert "Позиции" in response.text


def test_static_file(frontend_client: TestClient) -> None:
    response = frontend_client.get("/assets/app.js")

    assert response.status_code == 200
    assert response.text == "console.log(1)"


def test_unknown_api_path_is_404(frontend_client: TestClient) -> None:
    response = frontend_client.get(f"{API_V1_PREFIX}/no-such-route")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_api_still_works(frontend_client: TestClient) -> None:
    assert frontend_client.get(f"{API_V1_PREFIX}/health").json()["status"] == "ok"


def test_path_traversal_blocked(frontend_client: TestClient) -> None:
    response = frontend_client.get("/%2e%2e/secret.txt")

    assert "секрет" not in response.text


def test_not_built_frontend(migrated_settings: Settings, tmp_path: Path) -> None:
    settings = migrated_settings.model_copy(update={"frontend_dist_dir": tmp_path / "missing"})
    with TestClient(create_app(settings)) as client:
        response = client.get("/")

    assert response.status_code == 503
    assert "setup.bat" in response.json()["detail"]
