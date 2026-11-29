"""Тесты модулей-переключателей: наследование значений и API."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX
from app.core.features import Feature, FeatureScope, FeatureSource
from app.services.features import FEATURES, resolve_feature

FEATURES_URL = f"{API_V1_PREFIX}/features"
PROJECTS = f"{API_V1_PREFIX}/projects"


class TestResolve:
    def test_default(self) -> None:
        state = resolve_feature(FEATURES[Feature.ADS], {})

        assert state.enabled is True
        assert state.source is FeatureSource.DEFAULT

    def test_child_overrides_parent(self) -> None:
        values = {
            FeatureScope.GLOBAL: False,
            FeatureScope.PROJECT: True,
            FeatureScope.PROFILE: False,
        }

        state = resolve_feature(FEATURES[Feature.AI_ANSWERS], values)

        assert state.enabled is False
        assert state.source is FeatureSource.PROFILE

    def test_parent_used_when_child_inherits(self) -> None:
        values = {FeatureScope.GLOBAL: False}

        state = resolve_feature(FEATURES[Feature.AI_ANSWERS], values)

        assert state.enabled is False
        assert state.source is FeatureSource.GLOBAL

    def test_unsupported_scope_ignored(self) -> None:
        # Частотность не настраивается в профиле — такое значение не учитывается.
        values = {FeatureScope.PROJECT: False, FeatureScope.PROFILE: True}

        state = resolve_feature(FEATURES[Feature.FREQUENCY_BASE], values)

        assert state.enabled is False
        assert state.source is FeatureSource.PROJECT
        assert dict(state.values) == {FeatureScope.PROJECT: False}

    def test_all_features_described(self) -> None:
        assert set(FEATURES) == set(Feature)


def _state(response: dict[str, Any], feature: Feature) -> dict[str, Any]:
    states: list[dict[str, Any]] = response["features"]
    return next(item for item in states if item["feature"] == feature.value)


@pytest.fixture
def project_and_profile(client: TestClient) -> tuple[int, int]:
    project = client.post(PROJECTS, json={"name": "Сайт", "domain": "example.ru"}).json()
    profile = client.post(
        f"{PROJECTS}/{project['id']}/profiles",
        json={
            "engine": "yandex",
            "device": "desktop",
            "region_id": 213,
            "region_name": "Москва",
            "depth_pages": 1,
        },
    ).json()
    return project["id"], profile["id"]


class TestApi:
    def test_defaults(self, client: TestClient) -> None:
        response = client.get(FEATURES_URL).json()

        assert response["project_id"] is None
        assert len(response["features"]) == len(Feature)
        exact = _state(response, Feature.FREQUENCY_EXACT)
        assert exact["enabled"] is False
        assert exact["source"] == "default"
        assert "₽" in _state(response, Feature.AI_ANSWERS)["cost"]

    def test_inheritance_chain(
        self, client: TestClient, project_and_profile: tuple[int, int]
    ) -> None:
        project_id, profile_id = project_and_profile
        url = f"{FEATURES_URL}/{{}}/{{}}/ads"

        client.put(url.format("global", 0), json={"enabled": False})
        client.put(url.format("project", project_id), json={"enabled": True})
        response = client.put(url.format("profile", profile_id), json={"enabled": False}).json()

        ads = _state(response, Feature.ADS)
        assert response["project_id"] == project_id
        assert ads["enabled"] is False
        assert ads["source"] == "profile"
        assert ads["values"] == {"global": False, "project": True, "profile": False}

        project_view = client.get(FEATURES_URL, params={"project_id": project_id}).json()
        assert _state(project_view, Feature.ADS)["source"] == "project"
        assert _state(client.get(FEATURES_URL).json(), Feature.ADS)["enabled"] is False

    def test_reset_to_parent(
        self, client: TestClient, project_and_profile: tuple[int, int]
    ) -> None:
        project_id, _ = project_and_profile
        url = f"{FEATURES_URL}/project/{project_id}/ai_answers"
        client.put(url, json={"enabled": False})

        response = client.put(url, json={"enabled": None}).json()

        ai = _state(response, Feature.AI_ANSWERS)
        assert ai["enabled"] is True
        assert ai["source"] == "default"
        assert ai["values"] == {}

    def test_scope_not_allowed(
        self, client: TestClient, project_and_profile: tuple[int, int]
    ) -> None:
        project_id, profile_id = project_and_profile

        frequency = client.put(
            f"{FEATURES_URL}/profile/{profile_id}/frequency_base", json={"enabled": False}
        )
        mcp = client.put(f"{FEATURES_URL}/project/{project_id}/mcp_server", json={"enabled": True})

        assert frequency.status_code == 422
        assert "Частота" in frequency.json()["detail"]
        assert mcp.status_code == 422

    def test_global_id_must_be_zero(self, client: TestClient) -> None:
        response = client.put(f"{FEATURES_URL}/global/5/ads", json={"enabled": False})

        assert response.status_code == 422

    def test_unknown_objects(self, client: TestClient) -> None:
        assert client.get(FEATURES_URL, params={"project_id": 999}).status_code == 404
        assert client.get(FEATURES_URL, params={"profile_id": 999}).status_code == 404
        put = client.put(f"{FEATURES_URL}/project/999/ads", json={"enabled": False})
        assert put.status_code == 404

    def test_profile_from_other_project(
        self, client: TestClient, project_and_profile: tuple[int, int]
    ) -> None:
        _, profile_id = project_and_profile
        other = client.post(PROJECTS, json={"name": "Другой", "domain": "other.ru"}).json()

        response = client.get(
            FEATURES_URL, params={"project_id": other["id"], "profile_id": profile_id}
        )

        assert response.status_code == 422

    def test_deleted_project_values_removed(
        self, client: TestClient, project_and_profile: tuple[int, int]
    ) -> None:
        project_id, profile_id = project_and_profile
        client.put(f"{FEATURES_URL}/project/{project_id}/ads", json={"enabled": False})
        client.put(f"{FEATURES_URL}/profile/{profile_id}/ads", json={"enabled": False})
        client.delete(f"{PROJECTS}/{project_id}")

        # ID в SQLite могут переиспользоваться — у нового проекта не должно быть чужих значений.
        new = client.post(PROJECTS, json={"name": "Новый", "domain": "new.ru"}).json()
        response = client.get(FEATURES_URL, params={"project_id": new["id"]}).json()

        assert _state(response, Feature.ADS)["values"] == {}
