"""Маршруты запросов, групп, тегов и приоритетов."""

from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import SessionDep
from app.core.constants import QUERIES_PAGE_SIZE_DEFAULT, QUERIES_PAGE_SIZE_MAX
from app.models import QuerySource
from app.repositories.queries import QueryFilter
from app.schemas.queries import (
    BulkActionIn,
    BulkResult,
    GroupOut,
    PriorityOut,
    QueriesAddIn,
    QueriesAddResult,
    QueryOut,
    QueryPage,
    QuerySort,
    QueryUpdateIn,
    TagCountOut,
)
from app.services import queries as queries_service
from app.services.queries import NewQuery

router = APIRouter(tags=["Запросы"])


@router.get("/projects/{project_id}/queries", summary="Запросы проекта")
async def list_queries(
    session: SessionDep,
    project_id: int,
    group_id: Annotated[int | None, Query(description="Группа")] = None,
    no_group: Annotated[bool, Query(description="Только без группы")] = False,
    tag_id: Annotated[int | None, Query(description="Тег")] = None,
    profile_id: Annotated[int | None, Query(description="Профиль")] = None,
    priority_id: Annotated[int | None, Query(description="Приоритет")] = None,
    search: Annotated[str | None, Query(description="Поиск по тексту")] = None,
    sort: Annotated[QuerySort, Query(description="Сортировка")] = QuerySort.TEXT,
    offset: Annotated[int, Query(ge=0, description="Смещение")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=QUERIES_PAGE_SIZE_MAX, description="Размер страницы")
    ] = QUERIES_PAGE_SIZE_DEFAULT,
) -> QueryPage:
    """Запросы с фильтрами, сортировкой и постраничным выводом."""
    query_filter = QueryFilter(
        group_id=group_id,
        no_group=no_group,
        tag_id=tag_id,
        profile_id=profile_id,
        priority_id=priority_id,
        search=search,
    )
    return await queries_service.list_queries(
        session, project_id, query_filter, sort, offset, limit
    )


@router.post(
    "/projects/{project_id}/queries",
    status_code=status.HTTP_201_CREATED,
    summary="Добавить запросы списком",
)
async def add_queries(
    session: SessionDep, project_id: int, payload: QueriesAddIn
) -> QueriesAddResult:
    """Добавляет запросы (по одному в строке); дубли пропускаются."""
    await queries_service.require_priority(session, payload.priority_id)
    items = [
        NewQuery(
            row=row,
            text=text,
            group_name=payload.group_name,
            tag_names=payload.tag_names,
            target_url=payload.target_url,
            priority_id=payload.priority_id,
        )
        for row, text in enumerate(payload.texts, start=1)
        if text.strip()
    ]
    return await queries_service.upsert_queries(
        session,
        project_id,
        items,
        payload.profile_ids,
        update_existing=False,
        source=QuerySource.MANUAL,
    )


@router.post("/projects/{project_id}/queries/bulk", summary="Массовое действие")
async def bulk_action(session: SessionDep, project_id: int, payload: BulkActionIn) -> BulkResult:
    """Группа, теги, профили, приоритет или удаление для выбранных запросов."""
    return await queries_service.bulk_action(session, project_id, payload)


@router.put("/queries/{query_id}", summary="Изменить запрос")
async def update_query(session: SessionDep, query_id: int, payload: QueryUpdateIn) -> QueryOut:
    """Меняет текст, группу, теги, целевую страницу, приоритет и профили."""
    return await queries_service.update_query(session, query_id, payload)


@router.delete(
    "/queries/{query_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить запрос"
)
async def delete_query(session: SessionDep, query_id: int) -> None:
    """Удаляет запрос."""
    await queries_service.delete_query(session, query_id)


@router.get("/projects/{project_id}/groups", summary="Группы запросов")
async def list_groups(session: SessionDep, project_id: int) -> list[GroupOut]:
    """Группы проекта с числом запросов."""
    return await queries_service.list_groups(session, project_id)


@router.get("/projects/{project_id}/tags", summary="Теги запросов")
async def list_tags(session: SessionDep, project_id: int) -> list[TagCountOut]:
    """Теги проекта с числом запросов."""
    return await queries_service.list_tags(session, project_id)


@router.get("/priorities", summary="Уровни приоритета")
async def list_priorities(session: SessionDep) -> list[PriorityOut]:
    """Уровни приоритета по порядку (сначала самый высокий)."""
    return await queries_service.list_priorities(session)
