"""Маршруты быстрой проверки одного запроса."""

from fastapi import APIRouter, status

from app.api.deps import JsonSeoClientDep, SearchClientsDep, SessionDep
from app.schemas.quick_checks import (
    QuickCheckIn,
    QuickCheckOut,
    QuickCheckSummary,
    QuickEstimateOut,
)
from app.services.checks import quick as quick_service

router = APIRouter(tags=["Быстрая проверка"])


@router.post("/projects/{project_id}/quick-checks/estimate", summary="Стоимость быстрой проверки")
async def estimate(
    session: SessionDep, client: JsonSeoClientDep, project_id: int, payload: QuickCheckIn
) -> QuickEstimateOut:
    """Стоимость «от — до» и баланс (бесплатно)."""
    return await quick_service.estimate_quick(session, client, project_id, payload)


@router.post(
    "/projects/{project_id}/quick-checks",
    status_code=status.HTTP_201_CREATED,
    summary="Быстрая проверка",
)
async def run_quick(
    session: SessionDep,
    client: JsonSeoClientDep,
    search_clients: SearchClientsDep,
    project_id: int,
    payload: QuickCheckIn,
) -> QuickCheckOut:
    """Проверяет один запрос сразу (если хватает баланса) и сохраняет как разовую проверку."""
    return await quick_service.run_quick(session, client, search_clients, project_id, payload)


@router.get("/projects/{project_id}/quick-checks", summary="Последние быстрые проверки")
async def list_quick(session: SessionDep, project_id: int) -> list[QuickCheckSummary]:
    """Последние 50 быстрых проверок проекта, сначала новые."""
    return await quick_service.list_quick(session, project_id)


@router.get("/quick-checks/{check_id}", summary="Быстрая проверка с выдачей")
async def get_quick(session: SessionDep, check_id: int) -> QuickCheckOut:
    """Параметры, позиции и полная выдача быстрой проверки."""
    return await quick_service.get_quick(session, check_id)
