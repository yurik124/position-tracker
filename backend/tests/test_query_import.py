"""Тесты импорта запросов: разбор CSV/XLSX, сопоставление колонок, API."""

import io
from typing import Any

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from openpyxl.worksheet.worksheet import Worksheet

from app.core.constants import API_V1_PREFIX
from app.core.exceptions import InvalidInputError, NotFoundError
from app.schemas.imports import ImportField, ImportIn
from app.services.query_import import (
    ImportStore,
    Table,
    build_items,
    detect_delimiter,
    looks_like_header,
    read_table,
    suggest_mapping,
)

PROJECTS = f"{API_V1_PREFIX}/projects"

CSV_TEXT = (
    "Запрос;Группа;Теги;Целевая страница;Приоритет\n"
    "купить ноутбук;Ноутбуки;коммерция, акции;example.ru/notebooks/;высокий\n"
    "\n"
    "ноутбук игровой;Ноутбуки;;;Срочный\n"
)


def _xlsx(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    assert isinstance(sheet, Worksheet)
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


class TestReadTable:
    def test_csv_utf8_semicolon(self) -> None:
        table = read_table("q.csv", CSV_TEXT.encode("utf-8-sig"))

        assert table.file_type == "csv"
        assert table.encoding == "utf-8-sig"
        assert table.delimiter == ";"
        assert len(table.rows) == 3  # пустая строка убрана
        assert table.rows[1][2] == "коммерция, акции"
        assert table.width == 5

    def test_csv_cp1251_tab(self) -> None:
        content = "Запрос\tГруппа\nкупить ёлку\tПраздник\n".encode("cp1251")

        table = read_table("q.csv", content)

        assert table.encoding == "cp1251"
        assert table.delimiter == "\t"
        assert table.rows[1] == ["купить ёлку", "Праздник"]

    def test_csv_quoted_comma(self) -> None:
        table = read_table("q.csv", 'query,group\n"купить, недорого",A\n'.encode())

        assert table.rows[1] == ["купить, недорого", "A"]

    def test_txt_one_column(self) -> None:
        table = read_table("q.txt", "купить ноутбук\n  \nноутбук игровой\n".encode())

        assert table.delimiter is None
        assert table.rows == [["купить ноутбук"], ["ноутбук игровой"]]

    def test_xlsx(self) -> None:
        content = _xlsx([["Запрос", "Номер"], ["купить ноутбук", 15.0], [None, None], ["a", 2.5]])

        table = read_table("Книга.xlsx", content)

        assert table.file_type == "xlsx"
        assert table.rows == [["Запрос", "Номер"], ["купить ноутбук", "15"], ["a", "2.5"]]

    def test_xlsx_detected_by_signature(self) -> None:
        assert read_table("download", _xlsx([["a"]])).file_type == "xlsx"

    @pytest.mark.parametrize(
        ("name", "content", "message"),
        [
            ("old.xls", b"\xd0\xcf\x11\xe0", ".xls"),
            ("bad.xlsx", b"not a zip", "XLSX"),
            ("empty.csv", b"\n \n", "нет данных"),
        ],
    )
    def test_errors(self, name: str, content: bytes, message: str) -> None:
        with pytest.raises(InvalidInputError, match=message):
            read_table(name, content)


def test_detect_delimiter() -> None:
    assert detect_delimiter("a;b,c;d") == ";"
    assert detect_delimiter("\n\na,b") == ","
    assert detect_delimiter("один запрос") is None


def test_header_and_mapping() -> None:
    table = read_table("q.csv", CSV_TEXT.encode())

    assert looks_like_header(table.rows[0])
    assert not looks_like_header(table.rows[1])
    assert suggest_mapping(table, has_header=True) == {
        ImportField.QUERY: 0,
        ImportField.GROUP: 1,
        ImportField.TAGS: 2,
        ImportField.TARGET_URL: 3,
        ImportField.PRIORITY: 4,
    }
    assert suggest_mapping(table, has_header=False) == {ImportField.QUERY: 0}


def test_mapping_without_query_header() -> None:
    table = Table(rows=[["Группа", "Фраза поиска"], ["a", "b"]], file_type="csv")

    assert suggest_mapping(table, has_header=True) == {
        ImportField.GROUP: 0,
        ImportField.QUERY: 0,
    }


class TestBuildItems:
    table = Table(
        rows=[["Запрос", "Приоритет"], ["a", "Высокий"], ["b", "нет такого"]], file_type="csv"
    )

    def test_rows(self) -> None:
        data = ImportIn(
            upload_id="x",
            mapping={ImportField.QUERY: 0, ImportField.PRIORITY: 1},
            has_header=True,
        )

        items, issues = build_items(self.table, data, {"высокий": 7})

        assert [(i.row, i.text, i.priority_id) for i in items] == [(2, "a", 7), (3, "b", None)]
        assert [(i.row, "не найден" in i.reason) for i in issues] == [(3, True)]

    def test_header_row_imported_when_not_header(self) -> None:
        data = ImportIn(upload_id="x", mapping={ImportField.QUERY: 0}, has_header=False)

        items, _ = build_items(self.table, data, {})

        assert [i.text for i in items] == ["Запрос", "a", "b"]

    def test_query_column_required(self) -> None:
        data = ImportIn(upload_id="x", mapping={ImportField.GROUP: 0}, has_header=True)

        with pytest.raises(InvalidInputError, match="колонку с запросами"):
            build_items(self.table, data, {})

    def test_column_out_of_range(self) -> None:
        data = ImportIn(upload_id="x", mapping={ImportField.QUERY: 5}, has_header=True)

        with pytest.raises(InvalidInputError, match="Колонки 6"):
            build_items(self.table, data, {})


class TestImportStore:
    table = Table(rows=[["a"]], file_type="csv")

    def test_put_get_discard(self) -> None:
        store = ImportStore()
        upload_id = store.put(1, "f.csv", self.table)

        assert store.get(1, upload_id).table is self.table
        with pytest.raises(NotFoundError):
            store.get(2, upload_id)  # другой проект
        store.discard(upload_id)
        with pytest.raises(NotFoundError):
            store.get(1, upload_id)

    def test_keep_limit(self) -> None:
        store = ImportStore(keep=2)
        first = store.put(1, "1", self.table)
        store.put(1, "2", self.table)
        store.put(1, "3", self.table)

        with pytest.raises(NotFoundError):
            store.get(1, first)

    def test_ttl(self) -> None:
        store = ImportStore(ttl=-1)
        upload_id = store.put(1, "f", self.table)

        with pytest.raises(NotFoundError):
            store.get(1, upload_id)


def _project(client: TestClient) -> int:
    response = client.post(PROJECTS, json={"name": "Сайт", "domain": "example.ru"})
    project_id: int = response.json()["id"]
    return project_id


def _preview(client: TestClient, project_id: int, name: str, content: bytes) -> dict[str, Any]:
    response = client.post(
        f"{PROJECTS}/{project_id}/import/preview", files={"file": (name, content)}
    )
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


class TestApi:
    def test_preview_and_import(self, client: TestClient) -> None:
        project_id = _project(client)

        preview = _preview(client, project_id, "запросы.csv", CSV_TEXT.encode("cp1251"))

        assert preview["has_header"] is True
        assert preview["total_rows"] == 3
        assert preview["rows"][0][0] == "Запрос"
        assert preview["mapping"]["priority"] == 4
        response = client.post(
            f"{PROJECTS}/{project_id}/import",
            json={
                "upload_id": preview["upload_id"],
                "mapping": preview["mapping"],
                "has_header": True,
            },
        )
        assert response.status_code == 200, response.text
        result = response.json()
        assert result["added"] == 2
        assert result["total_rows"] == 2
        assert [issue["row"] for issue in result["issues"]] == [3]  # «Срочный» не найден

        items = client.get(f"{PROJECTS}/{project_id}/queries").json()["items"]
        first = items[0]
        assert first["text"] == "купить ноутбук"
        assert first["group_name"] == "Ноутбуки"
        assert [t["name"] for t in first["tags"]] == ["акции", "коммерция"]
        assert first["target_url"] == "https://example.ru/notebooks/"
        assert first["priority_name"] == "Высокий"
        assert first["source"] == "import"

        # Загрузка использована — повторный импорт невозможен.
        again = client.post(
            f"{PROJECTS}/{project_id}/import",
            json={"upload_id": preview["upload_id"], "mapping": {"query": 0}, "has_header": True},
        )
        assert again.status_code == 404

    def test_update_existing(self, client: TestClient) -> None:
        project_id = _project(client)
        client.post(f"{PROJECTS}/{project_id}/queries", json={"texts": ["Купить ноутбук"]})
        content = _xlsx([["Запрос", "Группа", "Теги"], ["купить  НОУТБУК", "Новая", "тег"]])

        def run(*, update: bool) -> dict[str, Any]:
            preview = _preview(client, project_id, "q.xlsx", content)
            response = client.post(
                f"{PROJECTS}/{project_id}/import",
                json={
                    "upload_id": preview["upload_id"],
                    "mapping": preview["mapping"],
                    "has_header": True,
                    "update_existing": update,
                },
            )
            result: dict[str, Any] = response.json()
            return result

        skipped = run(update=False)
        updated = run(update=True)

        assert (skipped["added"], skipped["duplicates"], skipped["updated"]) == (0, 1, 0)
        assert (updated["added"], updated["updated"]) == (0, 1)
        query = client.get(f"{PROJECTS}/{project_id}/queries").json()["items"][0]
        assert query["text"] == "Купить ноутбук"  # текст не меняется
        assert query["group_name"] == "Новая"
        assert [t["name"] for t in query["tags"]] == ["тег"]

    def test_bad_file(self, client: TestClient) -> None:
        project_id = _project(client)

        response = client.post(
            f"{PROJECTS}/{project_id}/import/preview", files={"file": ("a.xls", b"\xd0\xcf")}
        )

        assert response.status_code == 422
        assert ".xls" in response.json()["detail"]

    def test_unknown_upload(self, client: TestClient) -> None:
        project_id = _project(client)

        response = client.post(
            f"{PROJECTS}/{project_id}/import",
            json={"upload_id": "nope", "mapping": {"query": 0}, "has_header": False},
        )

        assert response.status_code == 404
