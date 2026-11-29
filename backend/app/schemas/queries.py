"""Схемы API запросов, групп, тегов и приоритетов."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field

from app.core.constants import QUERIES_BATCH_MAX
from app.models.query import (
    GROUP_NAME_MAX_LENGTH,
    QUERY_TEXT_MAX_LENGTH,
    URL_MAX_LENGTH,
    QuerySource,
)


class TagOut(BaseModel):
    """Тег."""

    id: int
    name: str = Field(description="Название")


class QueryOut(BaseModel):
    """Отслеживаемый запрос."""

    id: int
    text: str = Field(description="Текст запроса")
    group_id: int | None = Field(description="Группа")
    group_name: str | None = Field(description="Название группы")
    priority_id: int | None = Field(description="Приоритет")
    priority_name: str | None = Field(description="Название приоритета")
    target_url: str | None = Field(description="Целевая страница")
    source: QuerySource = Field(description="Откуда добавлен")
    created_at: datetime = Field(description="Когда добавлен (UTC)")
    tags: list[TagOut] = Field(description="Теги")
    profile_ids: list[int] = Field(description="Профили, в которых проверяется")


class QueryPage(BaseModel):
    """Страница списка запросов."""

    items: list[QueryOut] = Field(description="Запросы")
    total: int = Field(description="Всего запросов по фильтру")
    offset: int = Field(description="Смещение")
    limit: int = Field(description="Размер страницы")


class QuerySort(StrEnum):
    """Сортировка списка запросов (минус — по убыванию)."""

    TEXT = "text"
    TEXT_DESC = "-text"
    CREATED = "created_at"
    CREATED_DESC = "-created_at"


class QueryAttributes(BaseModel):
    """Группа, теги, целевая страница, приоритет и профили запроса."""

    group_name: str | None = Field(
        default=None,
        max_length=GROUP_NAME_MAX_LENGTH,
        description="Группа по названию (создаётся, если её нет); пусто — без группы",
    )
    tag_names: list[str] = Field(default_factory=list, description="Теги по названию")
    target_url: str | None = Field(
        default=None, max_length=URL_MAX_LENGTH, description="Целевая страница"
    )
    priority_id: int | None = Field(default=None, description="Приоритет")
    profile_ids: list[int] | None = Field(
        default=None, description="Профили проверки; не задано — все активные профили проекта"
    )


class QueriesAddIn(QueryAttributes):
    """Добавление запросов списком (одинаковые атрибуты для всех)."""

    texts: list[str] = Field(
        min_length=1, max_length=QUERIES_BATCH_MAX, description="Запросы, по одному в строке"
    )


class RowIssue(BaseModel):
    """Строка, которую не удалось добавить, или замечание к ней."""

    row: int = Field(description="Номер строки (с 1; в файле — среди непустых строк)")
    text: str = Field(description="Текст строки")
    reason: str = Field(description="Причина")


class QueriesAddResult(BaseModel):
    """Итог добавления запросов."""

    added: int = Field(description="Добавлено новых запросов")
    updated: int = Field(description="Обновлено существующих")
    duplicates: int = Field(description="Пропущено: запрос уже есть (или повторяется)")
    issues: list[RowIssue] = Field(description="Пропущенные строки и замечания (до 100)")


class QueryUpdateIn(QueryAttributes):
    """Изменение запроса (все поля заменяются)."""

    text: str = Field(min_length=1, max_length=QUERY_TEXT_MAX_LENGTH, description="Текст")
    profile_ids: list[int] | None = Field(
        default=None, description="Профили проверки; не задано — не менять"
    )


class BulkAction(StrEnum):
    """Массовое действие над запросами."""

    SET_GROUP = "set_group"  # group_name, пусто — убрать группу
    ADD_TAGS = "add_tags"  # tag_names
    REMOVE_TAGS = "remove_tags"  # tag_names
    SET_PROFILES = "set_profiles"  # profile_ids
    SET_PRIORITY = "set_priority"  # priority_id, пусто — убрать приоритет
    DELETE = "delete"


class BulkActionIn(BaseModel):
    """Массовое действие над выбранными запросами проекта."""

    query_ids: list[int] = Field(min_length=1, max_length=QUERIES_BATCH_MAX, description="Запросы")
    action: BulkAction = Field(description="Действие")
    group_name: str | None = Field(default=None, max_length=GROUP_NAME_MAX_LENGTH)
    tag_names: list[str] = Field(default_factory=list)
    profile_ids: list[int] = Field(default_factory=list)
    priority_id: int | None = None


class BulkResult(BaseModel):
    """Итог массового действия."""

    affected: int = Field(description="Сколько запросов изменено или удалено")


class GroupOut(BaseModel):
    """Группа запросов с числом запросов."""

    id: int
    name: str = Field(description="Название")
    queries_count: int = Field(description="Запросов в группе")


class TagCountOut(TagOut):
    """Тег с числом запросов."""

    queries_count: int = Field(description="Запросов с тегом")


class PriorityOut(BaseModel):
    """Уровень приоритета."""

    id: int
    name: str = Field(description="Название")
    position: int = Field(description="Порядок (0 — самый высокий)")
