"""Импорт запросов из CSV и XLSX с сопоставлением колонок.

Порядок: предпросмотр (файл разбирается, первые строки и предложенное
сопоставление возвращаются интерфейсу, разобранная таблица ждёт в памяти)
→ импорт по выбранному сопоставлению. Добавление — общей функцией
``upsert_queries``: дубли, группы, теги и профили работают так же, как при
добавлении списком.
"""

import asyncio
import csv
import io
import logging
import time
import uuid
import zipfile
from dataclasses import dataclass, field
from pathlib import PurePath

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from openpyxl.worksheet._read_only import ReadOnlyWorksheet
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.constants import (
    IMPORT_MAX_ROWS,
    IMPORT_PREVIEW_ROWS,
    IMPORT_UPLOAD_TTL_SECONDS,
    IMPORT_UPLOADS_KEEP,
)
from app.core.exceptions import InvalidInputError, NotFoundError
from app.models import QuerySource
from app.repositories import priorities as priorities_repository
from app.schemas.imports import ImportField, ImportIn, ImportPreview, ImportResult
from app.schemas.queries import RowIssue
from app.services.projects import require_project
from app.services.queries import NewQuery, clean_text, split_tags, upsert_queries

logger = logging.getLogger(__name__)

# Кодировки CSV по порядку попыток: UTF-8 (в т.ч. с BOM от Excel), затем Windows-1251.
_ENCODINGS = ("utf-8-sig", "cp1251")
_DELIMITERS = (";", "\t", ",")
_XLSX_SUFFIXES = {".xlsx", ".xlsm"}
_ZIP_SIGNATURE = b"PK\x03\x04"
# Заголовки колонок, по которым сопоставление предлагается автоматически.
HEADER_ALIASES: dict[ImportField, frozenset[str]] = {
    ImportField.QUERY: frozenset(
        {
            "запрос",
            "запросы",
            "ключ",
            "ключи",
            "ключевое слово",
            "ключевые слова",
            "ключевая фраза",
            "фраза",
            "keyword",
            "keywords",
            "query",
            "queries",
            "phrase",
        }
    ),
    ImportField.GROUP: frozenset({"группа", "группы", "кластер", "group", "cluster"}),
    ImportField.TAGS: frozenset({"тег", "теги", "метка", "метки", "tag", "tags", "labels"}),
    ImportField.TARGET_URL: frozenset(
        {
            "целевая страница",
            "целевой url",
            "страница",
            "url",
            "адрес",
            "релевантная страница",
            "landing",
            "landing page",
            "target",
            "target url",
            "page",
        }
    ),
    ImportField.PRIORITY: frozenset({"приоритет", "priority"}),
}


@dataclass(frozen=True, slots=True)
class Table:
    """Разобранный файл: строки ячеек (пустые строки убраны).

    Args:
        rows: Строки файла.
        file_type: ``csv`` или ``xlsx``.
        encoding: Кодировка CSV.
        delimiter: Разделитель CSV (``None`` — одна колонка).
    """

    rows: list[list[str]]
    file_type: str
    encoding: str | None = None
    delimiter: str | None = None

    @property
    def width(self) -> int:
        """Число колонок (по самой длинной строке)."""
        return max((len(row) for row in self.rows), default=0)


def _cell_text(value: object) -> str:
    """Значение ячейки XLSX как текст: целые числа — без «.0»."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def _without_empty(rows: list[list[str]]) -> list[list[str]]:
    """Убирает пустые строки и пробелы по краям ячеек."""
    cleaned = [[cell.strip() for cell in row] for row in rows]
    return [row for row in cleaned if any(row)]


def _read_xlsx(content: bytes) -> Table:
    """Первый лист книги XLSX.

    Raises:
        InvalidInputError: Файл повреждён или это не XLSX.
    """
    try:
        workbook = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError, OSError) as exc:
        raise InvalidInputError("Не удалось прочитать файл XLSX — он повреждён?") from exc
    try:
        sheet = workbook.worksheets[0]
        if not isinstance(sheet, ReadOnlyWorksheet | Worksheet):
            raise InvalidInputError("Первый лист книги — не таблица (диаграмма?)")
        rows = [[_cell_text(value) for value in row] for row in sheet.iter_rows(values_only=True)]
    finally:
        workbook.close()
    return Table(rows=_without_empty(rows), file_type="xlsx")


def _decode(content: bytes) -> tuple[str, str]:
    """Текст CSV и его кодировка.

    Raises:
        InvalidInputError: Кодировка не распознана.
    """
    for encoding in _ENCODINGS:
        try:
            return content.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    raise InvalidInputError("Не удалось определить кодировку файла — сохраните его в UTF-8")


def detect_delimiter(text: str) -> str | None:
    """Разделитель CSV по первой непустой строке: ``;``, табуляция или ``,``.

    Returns:
        Разделитель или ``None`` — в строке нет ни одного (одна колонка).
    """
    first = next((line for line in text.splitlines() if line.strip()), "")
    counts = {delimiter: first.count(delimiter) for delimiter in _DELIMITERS}
    best = max(_DELIMITERS, key=lambda delimiter: counts[delimiter])
    return best if counts[best] else None


def _read_csv(content: bytes) -> Table:
    """Таблица из CSV (или TXT: один запрос в строке)."""
    text, encoding = _decode(content)
    delimiter = detect_delimiter(text)
    if delimiter is None:
        rows = [[line] for line in text.splitlines()]
    else:
        rows = [list(row) for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
    return Table(rows=_without_empty(rows), file_type="csv", encoding=encoding, delimiter=delimiter)


def read_table(file_name: str, content: bytes) -> Table:
    """Разбирает файл: XLSX — по расширению или сигнатуре, остальное — как CSV.

    Raises:
        InvalidInputError: Старый формат XLS, повреждённый файл, пустой файл,
            слишком много строк.
    """
    suffix = PurePath(file_name).suffix.lower()
    if suffix == ".xls":
        raise InvalidInputError("Формат .xls не поддерживается — сохраните файл как .xlsx или CSV")
    if suffix in _XLSX_SUFFIXES or content.startswith(_ZIP_SIGNATURE):
        table = _read_xlsx(content)
    else:
        table = _read_csv(content)
    if not table.rows:
        raise InvalidInputError("В файле нет данных")
    if len(table.rows) > IMPORT_MAX_ROWS + 1:  # +1 — строка заголовков
        raise InvalidInputError(f"В файле больше {IMPORT_MAX_ROWS} строк — разбейте его на части")
    return table


def _header_field(cell: str) -> ImportField | None:
    """Поле, которому соответствует заголовок колонки."""
    name = clean_text(cell).casefold()
    return next((item for item, aliases in HEADER_ALIASES.items() if name in aliases), None)


def looks_like_header(row: list[str]) -> bool:
    """Похожа ли строка на заголовки колонок (есть хотя бы один известный заголовок)."""
    return any(_header_field(cell) is not None for cell in row)


def suggest_mapping(table: Table, *, has_header: bool) -> dict[ImportField, int]:
    """Предлагает сопоставление колонок по заголовкам; без них — запрос в первой колонке."""
    mapping: dict[ImportField, int] = {}
    if has_header:
        for index, cell in enumerate(table.rows[0]):
            found = _header_field(cell)
            if found is not None and found not in mapping:
                mapping[found] = index
    mapping.setdefault(ImportField.QUERY, 0)
    return mapping


@dataclass(slots=True)
class _Upload:
    """Разобранный файл, ожидающий импорта."""

    project_id: int
    file_name: str
    table: Table
    created: float = field(default_factory=time.monotonic)


class ImportStore:
    """Разобранные файлы в памяти между предпросмотром и импортом.

    Хранятся последние ``keep`` загрузок не дольше ``ttl`` секунд — файлы
    небольшие, пользователь один.
    """

    def __init__(
        self, ttl: float = IMPORT_UPLOAD_TTL_SECONDS, keep: int = IMPORT_UPLOADS_KEEP
    ) -> None:
        """Создаёт пустое хранилище."""
        self._ttl = ttl
        self._keep = keep
        self._uploads: dict[str, _Upload] = {}

    def _cleanup(self) -> None:
        """Удаляет устаревшие и лишние загрузки."""
        now = time.monotonic()
        for key in [k for k, v in self._uploads.items() if now - v.created > self._ttl]:
            del self._uploads[key]
        while len(self._uploads) > self._keep:
            del self._uploads[next(iter(self._uploads))]

    def put(self, project_id: int, file_name: str, table: Table) -> str:
        """Сохраняет таблицу и возвращает номер загрузки."""
        upload_id = uuid.uuid4().hex
        self._uploads[upload_id] = _Upload(project_id, file_name, table)
        self._cleanup()
        return upload_id

    def get(self, project_id: int, upload_id: str) -> _Upload:
        """Загрузка проекта по номеру.

        Raises:
            NotFoundError: Загрузки нет (устарела или из другого проекта).
        """
        self._cleanup()
        upload = self._uploads.get(upload_id)
        if upload is None or upload.project_id != project_id:
            raise NotFoundError("Загруженный файл не найден — загрузите его заново")
        return upload

    def discard(self, upload_id: str) -> None:
        """Удаляет загрузку после импорта."""
        self._uploads.pop(upload_id, None)


async def preview(
    session: AsyncSession, store: ImportStore, project_id: int, file_name: str, content: bytes
) -> ImportPreview:
    """Разбирает файл и возвращает предпросмотр с предложенным сопоставлением.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Файл не удалось разобрать.
    """
    await require_project(session, project_id)
    table = await asyncio.to_thread(read_table, file_name, content)
    has_header = looks_like_header(table.rows[0])
    upload_id = store.put(project_id, file_name, table)
    logger.info("Импорт: файл «%s», строк %s", file_name, len(table.rows))
    return ImportPreview(
        upload_id=upload_id,
        file_name=file_name,
        file_type=table.file_type,
        encoding=table.encoding,
        delimiter=table.delimiter,
        total_rows=len(table.rows),
        width=table.width,
        rows=table.rows[: IMPORT_PREVIEW_ROWS + 1],
        has_header=has_header,
        mapping=suggest_mapping(table, has_header=has_header),
    )


def _cell(row: list[str], index: int | None) -> str:
    """Ячейка строки по номеру колонки (нет колонки или ячейки — пустая строка)."""
    if index is None or index >= len(row):
        return ""
    return row[index]


def build_items(
    table: Table, data: ImportIn, priorities: dict[str, int]
) -> tuple[list[NewQuery], list[RowIssue]]:
    """Строки файла → запросы для добавления.

    Args:
        table: Разобранный файл.
        data: Сопоставление колонок и галочка «первая строка — заголовки».
        priorities: ID приоритетов по названию (``casefold``).

    Returns:
        Запросы и замечания (неизвестный приоритет: запрос добавляется без него).

    Raises:
        InvalidInputError: Не выбрана колонка запроса или номер колонки вне файла.
    """
    if ImportField.QUERY not in data.mapping:
        raise InvalidInputError("Выберите колонку с запросами")
    for item, index in data.mapping.items():
        if not 0 <= index < table.width:
            raise InvalidInputError(f"Колонки {index + 1} для поля «{item}» в файле нет")
    columns = {item: data.mapping.get(item) for item in ImportField}
    first = 1 if data.has_header else 0
    items: list[NewQuery] = []
    issues: list[RowIssue] = []
    for number, row in enumerate(table.rows[first:], start=first + 1):
        text = _cell(row, columns[ImportField.QUERY])
        priority_name = clean_text(_cell(row, columns[ImportField.PRIORITY]))
        priority_id = priorities.get(priority_name.casefold()) if priority_name else None
        if priority_name and priority_id is None:
            reason = f"приоритет «{priority_name}» не найден — запрос добавлен без приоритета"
            issues.append(RowIssue(row=number, text=text, reason=reason))
        items.append(
            NewQuery(
                row=number,
                text=text,
                group_name=_cell(row, columns[ImportField.GROUP]) or None,
                tag_names=split_tags(_cell(row, columns[ImportField.TAGS])),
                target_url=_cell(row, columns[ImportField.TARGET_URL]) or None,
                priority_id=priority_id,
            )
        )
    return items, issues


async def import_queries(
    session: AsyncSession, store: ImportStore, project_id: int, data: ImportIn
) -> ImportResult:
    """Импортирует запросы из загруженного файла.

    Raises:
        NotFoundError: Проекта или загрузки нет.
        InvalidInputError: Неверное сопоставление колонок или профили.
    """
    await require_project(session, project_id)
    upload = store.get(project_id, data.upload_id)
    priorities = {
        item.name.casefold(): item.id for item in await priorities_repository.list_all(session)
    }
    items, issues = build_items(upload.table, data, priorities)
    result = await upsert_queries(
        session,
        project_id,
        items,
        data.profile_ids,
        update_existing=data.update_existing,
        source=QuerySource.IMPORT,
        issues=issues,
    )
    store.discard(data.upload_id)
    logger.info("Импорт из «%s» завершён", upload.file_name)
    return ImportResult(**result.model_dump(), total_rows=len(items))
