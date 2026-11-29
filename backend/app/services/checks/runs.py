"""Запуски проверок: создание с проверкой баланса, остановка, продолжение, последние позиции."""

import logging
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.core.exceptions import AppError, ConflictError, InvalidInputError, NotFoundError
from app.models import CheckRun, CheckRunStatus, CheckRunType, CheckTask
from app.repositories import checks as checks_repository
from app.schemas.checks import CheckRunOut, CheckTarget, LatestPositionOut
from app.services import account as account_service
from app.services.checks.cost import format_rub
from app.services.checks.planning import estimate_plan, plan_check
from app.services.checks.runner import CheckRunner
from app.services.projects import require_project

logger = logging.getLogger(__name__)

# Состояния, из которых запуск можно продолжить (если остались невыполненные задачи
# или задачи с ошибкой): «готово» — чтобы повторить задачи, упавшие после всех повторов.
RESUMABLE = frozenset(
    {
        CheckRunStatus.DONE,
        CheckRunStatus.STOPPED,
        CheckRunStatus.INTERRUPTED,
        CheckRunStatus.FAILED,
    }
)
# Сколько последних запусков показывать в истории проекта.
RUNS_LIST_LIMIT = 50
_PAYMENT_REQUIRED = 402


class NotEnoughMoneyError(AppError):
    """Баланса jsonseo не хватает на худший случай проверки."""

    status_code = _PAYMENT_REQUIRED


def run_out(run: CheckRun) -> CheckRunOut:
    """Запуск → ответ API."""
    return CheckRunOut(
        id=run.id,
        project_id=run.project_id,
        run_type=run.run_type,
        status=run.status,
        created_at=run.created_at,
        started_at=run.started_at,
        finished_at=run.finished_at,
        estimate_low=run.estimate_low,
        estimate_high=run.estimate_high,
        actual_cost=run.actual_cost,
        tasks_total=run.tasks_total,
        tasks_done=run.tasks_done,
        tasks_failed=run.tasks_failed,
        error=run.error,
    )


async def start_check(
    session: AsyncSession,
    runner: CheckRunner,
    client: JsonSeoClient,
    project_id: int,
    target: CheckTarget,
) -> CheckRunOut:
    """Создаёт ручной запуск и начинает его в фоне.

    Перед запуском запрашивается баланс (бесплатно): если его не хватает на
    верхнюю границу оценки, запуск не создаётся.

    Raises:
        NotFoundError: Проекта нет.
        ConflictError: Уже идёт проверка.
        InvalidInputError: Нечего проверять или профили не из проекта.
        NotEnoughMoneyError: Не хватает баланса.
        SecretNotSetError, JsonSeoError: Не удалось узнать баланс.
    """
    if runner.busy:
        raise ConflictError("Уже идёт проверка — дождитесь её окончания или остановите")
    plan = await plan_check(session, project_id, target)
    if not plan:
        raise InvalidInputError("Нечего проверять: у выбранных запросов нет активных профилей")
    cost = estimate_plan(plan).total
    balance = (await account_service.get_balance(client)).balance
    if cost.high > balance:
        msg = (
            f"Не хватает денег: проверка стоит до {format_rub(cost.high)}, "
            f"на балансе {format_rub(balance)}"
        )
        raise NotEnoughMoneyError(msg)
    run = CheckRun(
        project_id=project_id,
        run_type=CheckRunType.MANUAL,
        status=CheckRunStatus.QUEUED,
        estimate_low=cost.low,
        estimate_high=cost.high,
        tasks_total=sum(len(item.query_ids) for item in plan),
    )
    session.add(run)
    await session.flush()
    session.add_all(
        CheckTask(
            run_id=run.id,
            query_id=query_id,
            profile_id=item.profile.id,
            depth_pages=item.profile.depth_pages,
            ai=item.ai,
            ads=item.ads,
        )
        for item in plan
        for query_id in item.query_ids
    )
    await session.commit()
    logger.info(
        "Проверка %s (проект %s): задач %s, оценка %s — %s",
        run.id,
        project_id,
        run.tasks_total,
        format_rub(cost.low),
        format_rub(cost.high),
    )
    runner.start(run.id)
    return run_out(run)


async def require_run(session: AsyncSession, run_id: int) -> CheckRun:
    """Запуск по ID.

    Raises:
        NotFoundError: Запуска нет.
    """
    run = await checks_repository.get_run(session, run_id)
    if run is None:
        raise NotFoundError(f"Проверка {run_id} не найдена")
    return run


async def get_run(session: AsyncSession, run_id: int) -> CheckRunOut:
    """Запуск по ID.

    Raises:
        NotFoundError: Запуска нет.
    """
    return run_out(await require_run(session, run_id))


async def list_runs(session: AsyncSession, project_id: int) -> list[CheckRunOut]:
    """Последние запуски проекта.

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    runs = await checks_repository.list_runs(session, project_id, RUNS_LIST_LIMIT)
    return [run_out(run) for run in runs]


async def current_run(session: AsyncSession, runner: CheckRunner) -> CheckRunOut | None:
    """Идущий запуск или ``None``."""
    run_id = runner.current_run_id
    if run_id is None:
        return None
    run = await checks_repository.get_run(session, run_id)
    return None if run is None else run_out(run)


async def stop_run(session: AsyncSession, runner: CheckRunner, run_id: int) -> CheckRunOut:
    """Просит остановить запуск: начатые задачи доделываются.

    Raises:
        NotFoundError: Запуска нет.
        ConflictError: Запуск не идёт.
    """
    run = await require_run(session, run_id)
    if not runner.request_stop(run_id):
        raise ConflictError("Эта проверка не идёт")
    return run_out(run)


async def resume_run(session: AsyncSession, runner: CheckRunner, run_id: int) -> CheckRunOut:
    """Продолжает запуск: невыполненные задачи и задачи с ошибкой (оплаченные не повторяются).

    Raises:
        NotFoundError: Запуска нет.
        ConflictError: Запуск нельзя продолжить или уже идёт другая проверка.
    """
    run = await require_run(session, run_id)
    if run.status not in RESUMABLE:
        raise ConflictError("Эту проверку нельзя продолжить")
    if runner.busy:
        raise ConflictError("Уже идёт проверка — дождитесь её окончания или остановите")
    if await checks_repository.count_pending(session, run_id) == 0:
        raise ConflictError("В проверке не осталось невыполненных задач")
    await checks_repository.reset_failed_tasks(session, run_id)
    run.tasks_failed = 0
    run.status = CheckRunStatus.QUEUED
    run.error = None
    await session.commit()
    runner.start(run_id)
    return run_out(run)


async def latest_positions(
    session: AsyncSession, project_id: int, profile_ids: Sequence[int] | None = None
) -> list[LatestPositionOut]:
    """Последняя позиция каждой пары «запрос × профиль» и изменение к предыдущей проверке.

    ``change`` > 0 — позиция улучшилась (например, была 10, стала 7 → +3).

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    rows = await checks_repository.latest_results(session, project_id, profile_ids)
    last: dict[tuple[int, int], LatestPositionOut] = {}
    previous: dict[tuple[int, int], int | None] = {}
    previous_found: set[tuple[int, int]] = set()
    for result, number in rows:
        key = (result.query_id, result.profile_id)
        if number == 1:
            last[key] = LatestPositionOut(
                query_id=result.query_id,
                profile_id=result.profile_id,
                checked_at=result.checked_at,
                organic_position=result.organic_position,
                actual_position=result.actual_position,
                url=result.url,
                depth_pages=result.depth_pages,
                has_ai_answer=result.has_ai_answer,
                cited_in_ai=result.cited_in_ai,
                site_in_ads=result.site_in_ads,
                previous_position=None,
                has_previous=False,
                change=None,
            )
        else:
            previous[key] = result.organic_position
            previous_found.add(key)
    for key, item in last.items():
        if key in previous_found:
            item.has_previous = True
            item.previous_position = previous[key]
            if item.previous_position is not None and item.organic_position is not None:
                item.change = item.previous_position - item.organic_position
    return sorted(last.values(), key=lambda item: (item.query_id, item.profile_id))
