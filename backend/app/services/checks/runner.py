"""Движок проверки позиций: выполняет задачи запуска в фоне.

Одновременно идёт один запуск. Задачи раздаются нескольким исполнителям
(не больше лимита параллельности jsonseo). Результат каждой задачи
сохраняется сразу, поэтому после сбоя или закрытия программы запуск можно
продолжить: выполненные (оплаченные) задачи повторно не отправляются.

Остановка:

- пользователь нажал «Остановить» — новые задачи не берутся, начатые доделываются;
- jsonseo ответил «нет денег» (402) или «неверный ключ» (403) — то же самое;
- программа закрывается — запуск помечается «прерван».
"""

import asyncio
import logging
from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients.search_engine import SearchEngine, SearchEngineClient, SearchRequest, SerpPage
from app.core.constants import JSONSEO_DEFAULT_CONCURRENCY
from app.core.exceptions import (
    AppError,
    ConflictError,
    JsonSeoAuthError,
    JsonSeoInsufficientFundsError,
    SecretNotSetError,
)
from app.db.types import utc_now
from app.models import (
    CheckProfile,
    CheckRun,
    CheckRunStatus,
    CheckTask,
    CheckTaskStatus,
    PositionResult,
    Project,
    SerpSnapshot,
)
from app.models.check import ERROR_MAX_LENGTH
from app.repositories import checks as checks_repository
from app.services.checks.cost import actual_serp_cost, format_rub
from app.services.checks.snapshot import SNAPSHOT_FORMAT_VERSION, dump_snapshot
from app.services.serp.positions import SiteMatcher, SitePositions, find_site

logger = logging.getLogger(__name__)

# Клиент поисковой системы по её названию.
SearchClientFactory = Callable[[SearchEngine], SearchEngineClient]

STOPPED_BY_USER = "Остановлено пользователем"
INTERRUPTED_ON_EXIT = "Программа закрыта во время проверки"
# Ошибки, после которых продолжать бессмысленно: следующие запросы упадут так же.
_FATAL_ERRORS = (JsonSeoInsufficientFundsError, JsonSeoAuthError, SecretNotSetError)


@dataclass(frozen=True, slots=True)
class _Job:
    """Задача, подготовленная к выполнению."""

    task_id: int
    query_id: int
    profile_id: int
    request: SearchRequest
    engine: SearchEngine


def _short(message: str) -> str:
    """Обрезает текст ошибки под размер столбца."""
    return message[:ERROR_MAX_LENGTH]


def build_request(task: CheckTask, text: str, profile: CheckProfile, domain: str) -> SearchRequest:
    """Запрос выдачи для задачи: глубина и модули — из задачи, остальное — из профиля."""
    return SearchRequest(
        text=text,
        region=profile.region_id,
        device=profile.device,
        pages=task.depth_pages,
        ai=task.ai,
        ads=task.ads,
        break_domain=domain if profile.break_domain else None,
    )


class CheckRunner:
    """Выполняет запуски проверок по одному.

    Args:
        session_factory: Фабрика сессий БД (у каждой записи — своя сессия).
        client_factory: Клиент поисковой системы по её названию.
        concurrency: Сколько задач выполнять одновременно.
    """

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        client_factory: SearchClientFactory,
        concurrency: int = JSONSEO_DEFAULT_CONCURRENCY,
    ) -> None:
        """Создаёт движок (запусков ещё нет)."""
        self._session_factory = session_factory
        self._client_factory = client_factory
        self._concurrency = concurrency
        self._task: asyncio.Task[None] | None = None
        self._run_id: int | None = None
        self._stop = asyncio.Event()
        self._stop_reason: str | None = None
        # SQLite пишет в один поток: записи исполнителей идут по очереди.
        self._write_lock = asyncio.Lock()

    @property
    def busy(self) -> bool:
        """Идёт ли сейчас запуск."""
        return self._task is not None and not self._task.done()

    @property
    def current_run_id(self) -> int | None:
        """ID идущего запуска или ``None``."""
        return self._run_id if self.busy else None

    def start(self, run_id: int) -> None:
        """Запускает выполнение в фоне.

        Raises:
            ConflictError: Уже идёт другой запуск.
        """
        if self.busy:
            raise ConflictError("Уже идёт проверка — дождитесь её окончания или остановите")
        self._run_id = run_id
        self._stop = asyncio.Event()
        self._stop_reason = None
        self._task = asyncio.create_task(self.execute(run_id), name=f"check-run-{run_id}")

    def request_stop(self, run_id: int) -> bool:
        """Просит остановить запуск: новые задачи не берутся, начатые доделываются.

        Returns:
            ``True``, если запуск шёл и будет остановлен.
        """
        if self.current_run_id != run_id:
            return False
        self._halt(STOPPED_BY_USER)
        return True

    async def wait(self) -> None:
        """Ждёт окончания текущего запуска (если он есть)."""
        if self._task is not None:
            await asyncio.gather(self._task, return_exceptions=True)

    async def shutdown(self) -> None:
        """Прерывает текущий запуск при закрытии программы."""
        if self.busy and self._task is not None:
            self._task.cancel()
            await self.wait()

    async def recover(self) -> int:
        """Помечает «прерванными» запуски, которые шли при прошлом закрытии программы.

        Returns:
            Сколько запусков помечено.
        """
        statuses = (CheckRunStatus.RUNNING, CheckRunStatus.QUEUED)
        async with self._session_factory() as session:
            runs = await checks_repository.runs_with_status(session, statuses)
            for run in runs:
                run.status = CheckRunStatus.INTERRUPTED
                run.error = INTERRUPTED_ON_EXIT
            await session.commit()
        if runs:
            logger.warning("Прерванных проверок с прошлого запуска: %s", len(runs))
        return len(runs)

    def _halt(self, reason: str) -> None:
        """Останавливает выдачу новых задач (причина — первая)."""
        if self._stop_reason is None:
            self._stop_reason = reason
        self._stop.set()

    async def execute(self, run_id: int) -> None:
        """Выполняет запуск до конца (или до остановки) и записывает итог."""
        try:
            jobs, site = await self._begin(run_id)
            queue: asyncio.Queue[_Job] = asyncio.Queue()
            for job in jobs:
                queue.put_nowait(job)
            workers = min(self._concurrency, len(jobs)) or 1
            await asyncio.gather(*(self._worker(run_id, queue, site) for _ in range(workers)))
            await self._finish(run_id)
        except asyncio.CancelledError:
            await self._finish(run_id, CheckRunStatus.INTERRUPTED, INTERRUPTED_ON_EXIT)
            raise
        except Exception as exc:
            logger.exception("Сбой проверки %s", run_id)
            await self._finish(run_id, CheckRunStatus.FAILED, _short(f"Сбой проверки: {exc}"))

    async def _begin(self, run_id: int) -> tuple[list[_Job], SiteMatcher]:
        """Переводит запуск в «идёт» и готовит задачи.

        Raises:
            AppError: Запуск или проект не найдены.
        """
        async with self._session_factory() as session:
            run = await checks_repository.get_run(session, run_id)
            if run is None:
                raise AppError(f"Запуск {run_id} не найден")
            project = await session.get(Project, run.project_id)
            if project is None:
                raise AppError(f"Проект {run.project_id} не найден")
            rows = await checks_repository.tasks_to_run(session, run_id)
            run.status = CheckRunStatus.RUNNING
            run.started_at = run.started_at or utc_now()
            run.finished_at = None
            run.error = None
            await session.commit()
            site = SiteMatcher.create(project.domain, project.mirrors, project.include_subdomains)
            jobs = [
                _Job(
                    task_id=task.id,
                    query_id=task.query_id,
                    profile_id=profile.id,
                    request=build_request(task, text, profile, project.domain),
                    engine=profile.engine,
                )
                for task, text, profile in rows
            ]
        logger.info("Проверка %s: задач к выполнению %s", run_id, len(jobs))
        return jobs, site

    async def _worker(self, run_id: int, queue: "asyncio.Queue[_Job]", site: SiteMatcher) -> None:
        """Берёт задачи из очереди, пока они есть и нет остановки."""
        while not self._stop.is_set():
            try:
                job = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            await self._run_job(run_id, job, site)

    async def _run_job(self, run_id: int, job: _Job, site: SiteMatcher) -> None:
        """Получает выдачу по задаче и сохраняет результат или ошибку."""
        try:
            page = await self._client_factory(job.engine).search(job.request)
        except _FATAL_ERRORS as exc:
            # Задача остаётся в очереди: денег не списали, после пополнения — «Продолжить».
            self._halt(exc.message)
            logger.warning("Проверка %s остановлена: %s", run_id, exc.message)
            return
        except AppError as exc:
            await self._save_failure(run_id, job, exc.message)
            return
        except Exception as exc:
            logger.exception("Задача %s: неожиданная ошибка", job.task_id)
            await self._save_failure(run_id, job, f"Неожиданная ошибка: {exc}")
            return
        await self._save_success(run_id, job, page, find_site(page, site))

    async def _save_success(
        self, run_id: int, job: _Job, page: SerpPage, positions: SitePositions
    ) -> None:
        """Сохраняет результат, снимок выдачи и стоимость задачи."""
        cost = actual_serp_cost(page)
        now = utc_now()
        result = PositionResult(
            run_id=run_id,
            task_id=job.task_id,
            query_id=job.query_id,
            profile_id=job.profile_id,
            checked_at=now,
            organic_position=positions.organic_position,
            actual_position=positions.actual_position,
            url=positions.url,
            site_urls=[card.url for card in positions.site_cards if card.url],
            depth_pages=job.request.pages,
            pages_paid=page.pages_paid,
            exhausted=page.exhausted,
            has_ai_answer=page.ai_answer is not None,
            cited_in_ai=positions.cited_in_ai,
            ads_count=len(page.ads),
            site_in_ads=positions.has_ads,
        )
        async with self._write_lock, self._session_factory() as session:
            session.add(result)
            await session.flush()
            session.add(
                SerpSnapshot(
                    result_id=result.id,
                    format_version=SNAPSHOT_FORMAT_VERSION,
                    data=dump_snapshot(page),
                )
            )
            await self._mark_task(session, job.task_id, CheckTaskStatus.DONE, cost=cost)
            run = await session.get(CheckRun, run_id)
            if run is not None:
                run.tasks_done += 1
                run.actual_cost += cost
            await session.commit()

    async def _save_failure(self, run_id: int, job: _Job, message: str) -> None:
        """Отмечает задачу как неудачную (её можно повторить через «Продолжить»)."""
        logger.warning("Проверка %s, задача %s: %s", run_id, job.task_id, message)
        async with self._write_lock, self._session_factory() as session:
            await self._mark_task(session, job.task_id, CheckTaskStatus.FAILED, error=message)
            run = await session.get(CheckRun, run_id)
            if run is not None:
                run.tasks_failed += 1
            await session.commit()

    @staticmethod
    async def _mark_task(
        session: AsyncSession,
        task_id: int,
        status: CheckTaskStatus,
        *,
        cost: Decimal | None = None,
        error: str | None = None,
    ) -> None:
        """Меняет состояние задачи (без commit)."""
        task = await session.get(CheckTask, task_id)
        if task is None:
            return
        task.status = status
        task.cost = cost
        task.error = _short(error) if error else None
        task.finished_at = utc_now()

    async def _finish(
        self, run_id: int, status: CheckRunStatus | None = None, error: str | None = None
    ) -> None:
        """Записывает итог запуска.

        Без явного состояния: «остановлен», если была остановка, иначе «готово».
        """
        if status is None:
            stopped = self._stop_reason is not None
            status = CheckRunStatus.STOPPED if stopped else CheckRunStatus.DONE
            error = self._stop_reason
        async with self._write_lock, self._session_factory() as session:
            run = await session.get(CheckRun, run_id)
            if run is None:
                return
            run.status = status
            run.error = error
            run.finished_at = utc_now()
            await session.commit()
            logger.info(
                "Проверка %s: %s, выполнено %s из %s, ошибок %s, стоимость %s",
                run_id,
                status.value,
                run.tasks_done,
                run.tasks_total,
                run.tasks_failed,
                format_rub(run.actual_cost),
            )
