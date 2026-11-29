"""Схемы API импорта запросов из файла."""

from enum import StrEnum

from pydantic import BaseModel, Field

from app.schemas.queries import QueriesAddResult


class ImportField(StrEnum):
    """Поле запроса, с которым сопоставляется колонка файла."""

    QUERY = "query"
    GROUP = "group"
    TAGS = "tags"
    TARGET_URL = "target_url"
    PRIORITY = "priority"


class ImportPreview(BaseModel):
    """Предпросмотр файла: первые строки и предложенное сопоставление колонок.

    ``rows`` — строки файла как есть (первая может быть заголовком): интерфейс
    сам показывает её как заголовок или как данные по галочке ``has_header``.
    """

    upload_id: str = Field(description="Номер загрузки для импорта (действует час)")
    file_name: str = Field(description="Имя файла")
    file_type: str = Field(description="csv или xlsx")
    encoding: str | None = Field(description="Кодировка CSV")
    delimiter: str | None = Field(description="Разделитель CSV; нет — одна колонка")
    total_rows: int = Field(description="Строк в файле (без пустых)")
    width: int = Field(description="Число колонок")
    rows: list[list[str]] = Field(description="Первые строки файла (до 21)")
    has_header: bool = Field(description="Похоже, что первая строка — заголовки")
    mapping: dict[ImportField, int] = Field(
        description="Предложенное сопоставление: поле → номер колонки (с 0)"
    )


class ImportIn(BaseModel):
    """Параметры импорта загруженного файла."""

    upload_id: str = Field(description="Номер загрузки из предпросмотра")
    mapping: dict[ImportField, int] = Field(
        description="Поле → номер колонки (с 0); поле «запрос» обязательно"
    )
    has_header: bool = Field(description="Первая строка — заголовки (не импортируется)")
    update_existing: bool = Field(
        default=False,
        description="Дополнить существующие запросы группой, тегами, страницей и приоритетом",
    )
    profile_ids: list[int] | None = Field(
        default=None, description="Профили для новых запросов; не задано — все активные"
    )


class ImportResult(QueriesAddResult):
    """Итог импорта."""

    total_rows: int = Field(description="Строк с данными в файле")
