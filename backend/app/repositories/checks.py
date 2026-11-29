"""Доступ к запускам проверок, задачам и результатам."""

from collections.abc import Collection, Sequence

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import (
    CheckProfile,
    CheckRun,
    CheckRunStatus,
    CheckRunType,
    CheckTask,
    CheckTaskStatus,
    PositionResult,
    Query,
)

# Задача с текстом запроса и профилем — всё, что нужно для запроса выдачи.
TaskRow = tuple[CheckTask, str, CheckProfile]
# Сколько последних результатов нужно для таблицы: последний и предыдущий.
_LAST_RESULTS = 2


async def get_run(session: AsyncSession, run_id: int) -> CheckRun | None:
    """Запуск по ID или ``None``."""
    return await session.get(CheckRun, run_id)


async def list_runs(session: AsyncSession, project_id: int, limit: int) -> list[CheckRun]:
    """Последние запуски проекта (сначала новые)."""
    rows = await session.execute(
        select(CheckRun)
        .where(CheckRun.project_id == project_id)
        .order_by(CheckRun.id.desc())
        .limit(limit)
    )
    return list(rows.scalars())


async def runs_with_status(
    session: AsyncSession, statuses: Collection[CheckRunStatus]
) -> list[CheckRun]:
    """Запуски в перечисленных состояниях."""
    rows = await session.execute(select(CheckRun).where(CheckRun.status.in_(list(statuses))))
    return list(rows.scalars())


async def tasks_to_run(session: AsyncSession, run_id: int) -> list[TaskRow]:
    """Невыполненные задачи запуска с текстом запроса и профилем."""
    rows = await session.execute(
        select(CheckTask, Query.text, CheckProfile)
        .join(Query, Query.id == CheckTask.query_id)
        .join(CheckProfile, CheckProfile.id == CheckTask.profile_id)
        .where(CheckTask.run_id == run_id, CheckTask.status == CheckTaskStatus.PENDING)
        .order_by(CheckTask.id)
    )
    return [(task, text, profile) for task, text, profile in rows]


async def reset_failed_tasks(session: AsyncSession, run_id: int) -> int:
    """Возвращает задачи с ошибкой в очередь (без commit).

    Returns:
        Сколько задач возвращено.
    """
    result = await session.execute(
        update(CheckTask)
        .where(CheckTask.run_id == run_id, CheckTask.status == CheckTaskStatus.FAILED)
        .values(status=CheckTaskStatus.PENDING, error=None, finished_at=None)
        .returning(CheckTask.id)
    )
    return len(result.all())


async def count_pending(session: AsyncSession, run_id: int) -> int:
    """Сколько задач запуска ещё не выполнено (в очереди или с ошибкой)."""
    statement = select(func.count(CheckTask.id)).where(
        CheckTask.run_id == run_id,
        CheckTask.status.in_([CheckTaskStatus.PENDING, CheckTaskStatus.FAILED]),
    )
    return (await session.execute(statement)).scalar_one()


async def latest_results(
    session: AsyncSession, project_id: int, profile_ids: Sequence[int] | None = None
) -> list[tuple[PositionResult, int]]:
    """Две последние плановые/ручные проверки каждой пары «запрос × профиль».

    Разовые быстрые проверки не учитываются — они не смешиваются с рядами.

    Returns:
        Пары (результат, номер: 1 — последний, 2 — предыдущий).
    """
    number = (
        func.row_number()
        .over(
            partition_by=(PositionResult.query_id, PositionResult.profile_id),
            order_by=(PositionResult.checked_at.desc(), PositionResult.id.desc()),
        )
        .label("number")
    )
    inner = (
        select(PositionResult, number)
        .join(Query, Query.id == PositionResult.query_id)
        .join(CheckRun, CheckRun.id == PositionResult.run_id)
        .where(Query.project_id == project_id, CheckRun.run_type != CheckRunType.QUICK)
    )
    if profile_ids is not None:
        inner = inner.where(PositionResult.profile_id.in_(list(profile_ids)))
    subquery = inner.subquery()
    result_alias = aliased(PositionResult, subquery)
    rows = await session.execute(
        select(result_alias, subquery.c.number).where(subquery.c.number <= _LAST_RESULTS)
    )
    return [(result, row_number) for result, row_number in rows]
