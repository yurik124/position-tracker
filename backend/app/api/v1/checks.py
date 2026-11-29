"""Маршруты проверок позиций: оценка стоимости, запуски, ход проверки, последние позиции."""

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Query, Request, status
from fastapi.responses import StreamingResponse

from app.api.deps import (
    CheckRunnerDep,
    JsonSeoClientDep,
    SessionDep,
    SessionFactoryDep,
)
from app.core.constants import CHECK_EVENTS_INTERVAL_SECONDS
from app.models import CheckRunStatus
from app.schemas.checks import CheckEstimateOut, CheckRunOut, CheckTarget, LatestPositionOut
from app.services.checks import planning
from app.services.checks import runs as runs_service

router = APIRouter(tags=["Проверки"])

# Пока запуск в этих состояниях, поток событий продолжается.
_ACTIVE = frozenset({CheckRunStatus.QUEUED, CheckRunStatus.RUNNING})


@router.post("/projects/{project_id}/checks/estimate", summary="Оценить стоимость проверки")
async def estimate(
    session: SessionDep, client: JsonSeoClientDep, project_id: int, payload: CheckTarget
) -> CheckEstimateOut:
    """Стоимость «от — до» по статьям и профилям, баланс и хватит ли его (бесплатно)."""
    return await planning.estimate(session, client, project_id, payload)


@router.post(
    "/projects/{project_id}/checks",
    status_code=status.HTTP_201_CREATED,
    summary="Запустить проверку",
)
async def start_check(
    session: SessionDep,
    runner: CheckRunnerDep,
    client: JsonSeoClientDep,
    project_id: int,
    payload: CheckTarget,
) -> CheckRunOut:
    """Создаёт запуск (если хватает баланса) и выполняет его в фоне."""
    return await runs_service.start_check(session, runner, client, project_id, payload)


@router.get("/projects/{project_id}/checks", summary="История проверок проекта")
async def list_runs(session: SessionDep, project_id: int) -> list[CheckRunOut]:
    """Последние 50 запусков, сначала новые."""
    return await runs_service.list_runs(session, project_id)


@router.get("/projects/{project_id}/positions", summary="Последние позиции")
async def latest_positions(
    session: SessionDep,
    project_id: int,
    profile_id: Annotated[list[int] | None, Query(description="Только эти профили")] = None,
) -> list[LatestPositionOut]:
    """Последняя позиция каждой пары «запрос × профиль» и изменение к предыдущей проверке."""
    return await runs_service.latest_positions(session, project_id, profile_id)


@router.get("/checks/current", summary="Идущая проверка")
async def current_run(session: SessionDep, runner: CheckRunnerDep) -> CheckRunOut | None:
    """Идущий запуск или ``null``."""
    return await runs_service.current_run(session, runner)


@router.get("/checks/{run_id}", summary="Проверка")
async def get_run(session: SessionDep, run_id: int) -> CheckRunOut:
    """Запуск по ID."""
    return await runs_service.get_run(session, run_id)


@router.post("/checks/{run_id}/stop", summary="Остановить проверку")
async def stop_run(session: SessionDep, runner: CheckRunnerDep, run_id: int) -> CheckRunOut:
    """Новые задачи не берутся, начатые доделываются."""
    return await runs_service.stop_run(session, runner, run_id)


@router.post("/checks/{run_id}/resume", summary="Продолжить проверку")
async def resume_run(session: SessionDep, runner: CheckRunnerDep, run_id: int) -> CheckRunOut:
    """Выполняет невыполненные задачи и задачи с ошибкой; оплаченные не повторяются."""
    return await runs_service.resume_run(session, runner, run_id)


@router.get(
    "/checks/{run_id}/events",
    summary="Ход проверки (SSE)",
    response_class=StreamingResponse,
)
async def run_events(
    request: Request, session: SessionDep, factory: SessionFactoryDep, run_id: int
) -> StreamingResponse:
    """Поток Server-Sent Events: состояние запуска (как ``GET /checks/{id}``) раз в секунду.

    Поток закрывается, когда проверка закончилась.
    """
    await runs_service.require_run(session, run_id)

    async def stream() -> AsyncIterator[str]:
        while True:
            async with factory() as poll_session:
                run = await runs_service.get_run(poll_session, run_id)
            yield f"event: progress\ndata: {run.model_dump_json()}\n\n"
            if run.status not in _ACTIVE or await request.is_disconnected():
                return
            await asyncio.sleep(CHECK_EVENTS_INTERVAL_SECONDS)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"}
    )
