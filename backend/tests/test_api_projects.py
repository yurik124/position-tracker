"""Тесты API проектов, профилей и значений конструктора."""

from typing import Any

from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX

PROJECTS = f"{API_V1_PREFIX}/projects"
PROFILES = f"{API_V1_PREFIX}/profiles"
DEFAULTS = f"{API_V1_PREFIX}/settings/profile-defaults"

MOSCOW_YANDEX = {"engine": "yandex", "id": 213, "name": "Москва"}
RUSSIA_YANDEX = {"engine": "yandex", "id": 225, "name": "Россия"}
MOSCOW_GOOGLE = {"engine": "google", "id": 1011969, "name": "Москва"}


def _create_project(client: TestClient, **overrides: object) -> dict[str, Any]:
    payload = {"name": "Мой сайт", "domain": "https://www.Example.ru/", **overrides}
    response = client.post(PROJECTS, json=payload)
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def _profile_payload(**overrides: object) -> dict[str, Any]:
    return {
        "engine": "yandex",
        "device": "desktop",
        "region_id": 213,
        "region_name": "Москва",
        "depth_pages": 10,
        **overrides,
    }


class TestProjects:
    def test_create_normalizes(self, client: TestClient) -> None:
        project = _create_project(client, mirrors=["example.com", "www.example.ru", "пример.рф"])

        assert project["domain"] == "example.ru"
        assert project["mirrors"] == ["example.com", "xn--e1afmkfd.xn--p1ai"]
        assert project["include_subdomains"] is False
        assert project["profiles_count"] == 0
        assert project["queries_count"] == 0

    def test_list_sorted_by_name(self, client: TestClient) -> None:
        _create_project(client, name="Бета")
        _create_project(client, name="Альфа")

        names = [p["name"] for p in client.get(PROJECTS).json()]

        assert names == ["Альфа", "Бета"]

    def test_duplicate_name(self, client: TestClient) -> None:
        _create_project(client, name="Сайт")

        response = client.post(PROJECTS, json={"name": "сайт", "domain": "other.ru"})

        assert response.status_code == 409
        assert "уже есть" in response.json()["detail"]

    def test_bad_domain(self, client: TestClient) -> None:
        response = client.post(PROJECTS, json={"name": "Сайт", "domain": "не домен"})

        assert response.status_code == 422
        assert "домен" in response.json()["detail"]

    def test_update(self, client: TestClient) -> None:
        project = _create_project(client)

        response = client.put(
            f"{PROJECTS}/{project['id']}",
            json={"name": "Новое имя", "domain": "new.ru", "include_subdomains": True},
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Новое имя"
        assert response.json()["domain"] == "new.ru"
        assert response.json()["include_subdomains"] is True

    def test_update_keeps_own_name(self, client: TestClient) -> None:
        project = _create_project(client, name="Сайт")

        response = client.put(
            f"{PROJECTS}/{project['id']}", json={"name": "Сайт", "domain": "a.ru"}
        )

        assert response.status_code == 200

    def test_not_found(self, client: TestClient) -> None:
        assert client.get(f"{PROJECTS}/999").status_code == 404
        assert client.delete(f"{PROJECTS}/999").status_code == 404

    def test_delete_with_profiles(self, client: TestClient) -> None:
        project = _create_project(client)
        client.post(f"{PROJECTS}/{project['id']}/profiles", json=_profile_payload())

        assert client.delete(f"{PROJECTS}/{project['id']}").status_code == 204
        assert client.get(PROJECTS).json() == []


class TestProfiles:
    def test_create_with_auto_name(self, client: TestClient) -> None:
        project = _create_project(client)

        response = client.post(f"{PROJECTS}/{project['id']}/profiles", json=_profile_payload())

        assert response.status_code == 201
        profile = response.json()
        assert profile["name"] == "Яндекс · ПК · Москва"
        assert profile["break_domain"] is False
        assert profile["is_active"] is True
        assert profile["queries_count"] == 0
        assert client.get(f"{PROJECTS}/{project['id']}").json()["profiles_count"] == 1

    def test_custom_name(self, client: TestClient) -> None:
        project = _create_project(client)

        response = client.post(
            f"{PROJECTS}/{project['id']}/profiles", json=_profile_payload(name="Главный")
        )

        assert response.json()["name"] == "Главный"

    def test_duplicate(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles"
        client.post(url, json=_profile_payload())

        response = client.post(url, json=_profile_payload(depth_pages=5))

        assert response.status_code == 409

    def test_google_tablet_rejected(self, client: TestClient) -> None:
        project = _create_project(client)

        response = client.post(
            f"{PROJECTS}/{project['id']}/profiles",
            json=_profile_payload(engine="google", device="tablet"),
        )

        assert response.status_code == 422
        assert "Google" in response.json()["detail"]

    def test_depth_limits(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles"

        assert client.post(url, json=_profile_payload(depth_pages=0)).status_code == 422
        assert client.post(url, json=_profile_payload(depth_pages=21)).status_code == 422

    def test_update_and_delete(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles"
        profile = client.post(url, json=_profile_payload()).json()

        response = client.put(
            f"{PROFILES}/{profile['id']}",
            json=_profile_payload(depth_pages=3, break_domain=True, is_active=False),
        )

        assert response.status_code == 200
        assert response.json()["depth_pages"] == 3
        assert response.json()["break_domain"] is True
        assert response.json()["is_active"] is False
        assert client.delete(f"{PROFILES}/{profile['id']}").status_code == 204
        assert client.get(url).json() == []

    def test_update_into_existing(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles"
        client.post(url, json=_profile_payload())
        other = client.post(url, json=_profile_payload(device="mobile")).json()

        response = client.put(f"{PROFILES}/{other['id']}", json=_profile_payload())

        assert response.status_code == 409

    def test_unknown_project(self, client: TestClient) -> None:
        assert client.get(f"{PROJECTS}/999/profiles").status_code == 404
        assert client.put(f"{PROFILES}/999", json=_profile_payload()).status_code == 404


class TestBatch:
    def test_all_combinations(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles/batch"
        client.post(f"{PROJECTS}/{project['id']}/profiles", json=_profile_payload())

        response = client.post(
            url,
            json={
                "regions": [MOSCOW_YANDEX, RUSSIA_YANDEX, MOSCOW_GOOGLE, MOSCOW_YANDEX],
                "devices": ["desktop", "mobile", "tablet"],
                "depth_pages": 5,
            },
        )

        assert response.status_code == 201
        result = response.json()
        created = {p["name"] for p in result["created"]}
        assert created == {
            "Яндекс · Мобильные · Москва",
            "Яндекс · Планшет · Москва",
            "Яндекс · ПК · Россия",
            "Яндекс · Мобильные · Россия",
            "Яндекс · Планшет · Россия",
            "Google · ПК · Москва",
            "Google · Мобильные · Москва",
        }
        assert all(p["depth_pages"] == 5 for p in result["created"])
        reasons = {(s["name"], s["reason"]) for s in result["skipped"]}
        assert ("Яндекс · ПК · Москва", "такой профиль уже есть") in reasons
        assert ("Яндекс · Мобильные · Москва", "повторяется в списке") in reasons
        assert any(name == "Google · Планшет · Москва" for name, _ in reasons)
        assert len(client.get(f"{PROJECTS}/{project['id']}/profiles").json()) == 8

    def test_validation(self, client: TestClient) -> None:
        project = _create_project(client)
        url = f"{PROJECTS}/{project['id']}/profiles/batch"

        response = client.post(url, json={"regions": [], "devices": ["desktop"], "depth_pages": 1})

        assert response.status_code == 422


class TestDefaults:
    def test_fallback(self, client: TestClient) -> None:
        assert client.get(DEFAULTS).json() == {
            "engines": ["yandex", "google"],
            "devices": ["desktop", "mobile"],
            "depth_pages": 10,
            "break_domain": False,
        }

    def test_save(self, client: TestClient) -> None:
        payload = {
            "engines": ["yandex"],
            "devices": ["mobile"],
            "depth_pages": 3,
            "break_domain": True,
        }

        assert client.put(DEFAULTS, json=payload).json() == payload
        assert client.get(DEFAULTS).json() == payload
