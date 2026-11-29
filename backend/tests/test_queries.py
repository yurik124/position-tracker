"""Тесты запросов: нормализация, добавление, изменение, массовые действия, фильтры."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.constants import API_V1_PREFIX
from app.core.exceptions import InvalidInputError
from app.services.queries import (
    NewQuery,
    normalize_query_text,
    normalize_target_url,
    split_tags,
    validate_new_query,
)

PROJECTS = f"{API_V1_PREFIX}/projects"
QUERIES = f"{API_V1_PREFIX}/queries"


class TestNormalize:
    def test_query_text(self) -> None:
        assert normalize_query_text("  Купить   Ёлку\tв Москве ") == "купить елку в москве"

    def test_split_tags(self) -> None:
        assert split_tags(" коммерция; ноутбуки ,акции;;Коммерция ") == [
            "коммерция",
            "ноутбуки",
            "акции",
            "Коммерция",
        ]

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            (None, None),
            ("  ", None),
            ("https://example.ru/a/", "https://example.ru/a/"),
            ("HTTP://example.ru", "HTTP://example.ru"),
            ("/catalog/", "/catalog/"),
            ("example.ru/catalog/", "https://example.ru/catalog/"),
        ],
    )
    def test_target_url(self, raw: str | None, expected: str | None) -> None:
        assert normalize_target_url(raw) == expected

    def test_target_url_with_spaces(self) -> None:
        with pytest.raises(InvalidInputError):
            normalize_target_url("example.ru/a b")

    @pytest.mark.parametrize(
        ("item", "reason"),
        [
            (NewQuery(row=1, text="  "), "пустой запрос"),
            (NewQuery(row=1, text="я" * 401), "длиннее 400"),
            (NewQuery(row=1, text="ok", group_name="г" * 201), "группы"),
            (NewQuery(row=1, text="ok", tag_names=["т" * 101]), "тег"),
            (NewQuery(row=1, text="ok", target_url="a b"), "пробелы"),
        ],
    )
    def test_validate(self, item: NewQuery, reason: str) -> None:
        result = validate_new_query(item)
        assert result is not None
        assert reason in result

    def test_validate_ok(self) -> None:
        assert validate_new_query(NewQuery(row=1, text="купить ноутбук")) is None


def _project(client: TestClient) -> int:
    project_id: int = client.post(PROJECTS, json={"name": "Сайт", "domain": "example.ru"}).json()[
        "id"
    ]
    return project_id


def _profile(client: TestClient, project_id: int, device: str, *, active: bool = True) -> int:
    response = client.post(
        f"{PROJECTS}/{project_id}/profiles",
        json={
            "engine": "yandex",
            "device": device,
            "region_id": 213,
            "region_name": "Москва",
            "depth_pages": 1,
            "is_active": active,
        },
    )
    profile_id: int = response.json()["id"]
    return profile_id


def _add(client: TestClient, project_id: int, texts: list[str], **extra: object) -> dict[str, Any]:
    response = client.post(f"{PROJECTS}/{project_id}/queries", json={"texts": texts, **extra})
    assert response.status_code == 201, response.text
    result: dict[str, Any] = response.json()
    return result


def _items(client: TestClient, project_id: int, **params: str | int | bool) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = client.get(
        f"{PROJECTS}/{project_id}/queries", params=params
    ).json()["items"]
    return items


class TestAdd:
    def test_add_with_duplicates(self, client: TestClient) -> None:
        project_id = _project(client)
        active = _profile(client, project_id, "desktop")
        _profile(client, project_id, "mobile", active=False)

        result = _add(
            client,
            project_id,
            ["Купить  ноутбук", "купить ноутбук", "", "Ноутбук Ёлка", "я" * 401],
            group_name="Ноутбуки",
            tag_names=["коммерция"],
            target_url="example.ru/notebooks/",
        )

        assert result["added"] == 2
        assert result["duplicates"] == 1
        assert [issue["row"] for issue in result["issues"]] == [5]
        items = _items(client, project_id)
        assert [item["text"] for item in items] == ["Купить ноутбук", "Ноутбук Ёлка"]
        first = items[0]
        assert first["group_name"] == "Ноутбуки"
        assert [tag["name"] for tag in first["tags"]] == ["коммерция"]
        assert first["target_url"] == "https://example.ru/notebooks/"
        assert first["source"] == "manual"
        assert first["profile_ids"] == [active]  # только активные профили

    def test_existing_skipped(self, client: TestClient) -> None:
        project_id = _project(client)
        _add(client, project_id, ["ноутбук"])

        result = _add(client, project_id, ["НОУТБУК", "планшет"])

        assert result["added"] == 1
        assert result["duplicates"] == 1

    def test_explicit_profiles(self, client: TestClient) -> None:
        project_id = _project(client)
        _profile(client, project_id, "desktop")
        inactive = _profile(client, project_id, "mobile", active=False)

        _add(client, project_id, ["ноутбук"], profile_ids=[inactive])

        assert _items(client, project_id)[0]["profile_ids"] == [inactive]

    def test_foreign_profile_rejected(self, client: TestClient) -> None:
        project_id = _project(client)
        other = client.post(PROJECTS, json={"name": "Другой", "domain": "other.ru"}).json()["id"]
        foreign = _profile(client, other, "desktop")

        response = client.post(
            f"{PROJECTS}/{project_id}/queries", json={"texts": ["a"], "profile_ids": [foreign]}
        )

        assert response.status_code == 422

    def test_unknown_priority(self, client: TestClient) -> None:
        project_id = _project(client)

        response = client.post(
            f"{PROJECTS}/{project_id}/queries", json={"texts": ["a"], "priority_id": 999}
        )

        assert response.status_code == 422

    def test_groups_and_tags_reused(self, client: TestClient) -> None:
        project_id = _project(client)
        _add(client, project_id, ["a"], group_name="Группа", tag_names=["Тег"])
        _add(client, project_id, ["b"], group_name="группа", tag_names=["тег", "Новый"])

        groups = client.get(f"{PROJECTS}/{project_id}/groups").json()
        tags = client.get(f"{PROJECTS}/{project_id}/tags").json()

        assert [(g["name"], g["queries_count"]) for g in groups] == [("Группа", 2)]
        assert {t["name"]: t["queries_count"] for t in tags} == {"Тег": 2, "Новый": 1}


class TestListAndFilters:
    @pytest.fixture
    def project_id(self, client: TestClient) -> int:
        project_id = _project(client)
        _add(client, project_id, ["купить ноутбук", "ноутбук 100%"], group_name="Ноутбуки")
        _add(client, project_id, ["планшет"], tag_names=["акция"])
        return project_id

    def test_search(self, client: TestClient, project_id: int) -> None:
        assert [i["text"] for i in _items(client, project_id, search="НОУТ")] == [
            "купить ноутбук",
            "ноутбук 100%",
        ]
        assert [i["text"] for i in _items(client, project_id, search="100%")] == ["ноутбук 100%"]
        assert _items(client, project_id, search="%") == _items(client, project_id, search="100%")

    def test_group_filters(self, client: TestClient, project_id: int) -> None:
        group_id = client.get(f"{PROJECTS}/{project_id}/groups").json()[0]["id"]

        assert len(_items(client, project_id, group_id=group_id)) == 2
        assert [i["text"] for i in _items(client, project_id, no_group=True)] == ["планшет"]

    def test_tag_filter(self, client: TestClient, project_id: int) -> None:
        tag_id = client.get(f"{PROJECTS}/{project_id}/tags").json()[0]["id"]

        assert [i["text"] for i in _items(client, project_id, tag_id=tag_id)] == ["планшет"]

    def test_sort_and_page(self, client: TestClient, project_id: int) -> None:
        page = client.get(
            f"{PROJECTS}/{project_id}/queries", params={"sort": "-text", "limit": 2, "offset": 1}
        ).json()

        assert page["total"] == 3
        assert [i["text"] for i in page["items"]] == ["ноутбук 100%", "купить ноутбук"]


class TestUpdateAndDelete:
    def test_update(self, client: TestClient) -> None:
        project_id = _project(client)
        profile_id = _profile(client, project_id, "desktop")
        _add(client, project_id, ["ноутбук"], profile_ids=[])
        query = _items(client, project_id)[0]
        priority_id = client.get(f"{API_V1_PREFIX}/priorities").json()[0]["id"]

        response = client.put(
            f"{QUERIES}/{query['id']}",
            json={
                "text": "Ноутбук  игровой",
                "group_name": "Игры",
                "tag_names": ["а", "б"],
                "target_url": "/games/",
                "priority_id": priority_id,
                "profile_ids": [profile_id],
            },
        )

        assert response.status_code == 200, response.text
        updated = response.json()
        assert updated["text"] == "Ноутбук игровой"
        assert updated["group_name"] == "Игры"
        assert [t["name"] for t in updated["tags"]] == ["а", "б"]
        assert updated["target_url"] == "/games/"
        assert updated["priority_name"] == "Высокий"
        assert updated["profile_ids"] == [profile_id]

    def test_update_conflict(self, client: TestClient) -> None:
        project_id = _project(client)
        _add(client, project_id, ["a", "b"])
        query = _items(client, project_id)[0]

        response = client.put(f"{QUERIES}/{query['id']}", json={"text": "B"})

        assert response.status_code == 409

    def test_delete(self, client: TestClient) -> None:
        project_id = _project(client)
        _add(client, project_id, ["a"])
        query = _items(client, project_id)[0]

        assert client.delete(f"{QUERIES}/{query['id']}").status_code == 204
        assert client.delete(f"{QUERIES}/{query['id']}").status_code == 404


class TestBulk:
    def _bulk(self, client: TestClient, project_id: int, **payload: object) -> int:
        response = client.post(f"{PROJECTS}/{project_id}/queries/bulk", json=payload)
        assert response.status_code == 200, response.text
        affected: int = response.json()["affected"]
        return affected

    def test_actions(self, client: TestClient) -> None:
        project_id = _project(client)
        profile_id = _profile(client, project_id, "desktop")
        _add(client, project_id, ["a", "b", "c"], profile_ids=[], tag_names=["старый"])
        ids = [i["id"] for i in _items(client, project_id)]
        priority_id = client.get(f"{API_V1_PREFIX}/priorities").json()[1]["id"]

        self._bulk(client, project_id, query_ids=ids[:2], action="set_group", group_name="Г")
        self._bulk(client, project_id, query_ids=ids, action="add_tags", tag_names=["новый"])
        self._bulk(client, project_id, query_ids=ids, action="remove_tags", tag_names=["СТАРЫЙ"])
        self._bulk(
            client, project_id, query_ids=ids, action="set_profiles", profile_ids=[profile_id]
        )
        self._bulk(
            client, project_id, query_ids=ids[:1], action="set_priority", priority_id=priority_id
        )

        items = _items(client, project_id)
        assert [i["group_name"] for i in items] == ["Г", "Г", None]
        assert all([t["name"] for t in i["tags"]] == ["новый"] for i in items)
        assert all(i["profile_ids"] == [profile_id] for i in items)
        assert [i["priority_name"] for i in items] == ["Средний", None, None]

    def test_delete_ignores_foreign_ids(self, client: TestClient) -> None:
        project_id = _project(client)
        other = client.post(PROJECTS, json={"name": "Другой", "domain": "other.ru"}).json()["id"]
        _add(client, project_id, ["a", "b"])
        _add(client, other, ["c"])
        ids = [i["id"] for i in _items(client, project_id)]
        foreign = _items(client, other)[0]["id"]

        affected = self._bulk(client, project_id, query_ids=[*ids, foreign], action="delete")

        assert affected == 2
        assert len(_items(client, other)) == 1
