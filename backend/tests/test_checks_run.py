"""Тесты движка проверки: запуск, результаты, остановка, продолжение, последние позиции."""

import asyncio
import copy
import time
from collections.abc import AsyncIterator, Callable
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.clients.jsonseo.engines import to_serp_page
from app.clients.jsonseo.schemas import SearchResponse
from app.clients.search_engine import (
    CardType,
    Device,
    SearchEngine,
    SearchRequest,
    SerpCard,
    SerpPage,
)
from app.core.config import Settings
from app.core.constants import API_V1_PREFIX, SECRET_JSONSEO_API_KEY
from app.core.exceptions import (
    ConflictError,
    JsonSeoInsufficientFundsError,
    JsonSeoUnavailableError,
)
from app.core.secrets import MemoryBackend
from app.db.session import create_engine, create_session_factory
from app.models import (
    CheckProfile,
    CheckRun,
    CheckRunStatus,
    CheckRunType,
    CheckTask,
    PositionResult,
    Project,
    Query,
    SerpSnapshot,
)
from app.services.checks.runner import INTERRUPTED_ON_EXIT, STOPPED_BY_USER, CheckRunner
from app.services.checks.snapshot import dump_snapshot, load_snapshot

PROJECTS = f"{API_V1_PREFIX}/projects"
CHECKS = f"{API_V1_PREFIX}/checks"
JsonSeoResponses = dict[str, dict[str, Any] | Exception]
FixtureLoader = Callable[..., dict[str, Any]]
Factory = async_sessionmaker[AsyncSession]
ACTIVE = {"queued", "running"}


def _serp(domains: list[str]) -> dict[str, Any]:
    """Ответ /yandex: органика из перечисленных доменов, без рекламы и ИИ-ответа."""
    return {
        "pages": 1,
        "exhausted": False,
        "results": [
            {"type": "organic", "url": f"https://{domain}/page/", "domain": domain, "title": "t"}
            for domain in domains
        ],
    }


@pytest.fixture
def api(
    client: TestClient,
    secret_backend: MemoryBackend,
    jsonseo_responses: JsonSeoResponses,
) -> TestClient:
    """Клиент API с ключом jsonseo и балансом 10 ₽."""
    secret_backend.set(SECRET_JSONSEO_API_KEY, "key")
    jsonseo_responses["/balance"] = {"balance": 10, "currency": "RUB"}
    return client


def _project(api: TestClient, queries: list[str], devices: tuple[str, ...] = ("desktop",)) -> int:
    project_id: int = api.post(PROJECTS, json={"name": "Сайт", "domain": "my-site.example"}).json()[
        "id"
    ]
    for device in devices:
        api.post(
            f"{PROJECTS}/{project_id}/profiles",
            json={
                "engine": "yandex",
                "device": device,
                "region_id": 213,
                "region_name": "Москва",
                "depth_pages": 3,
            },
        )
    if queries:
        api.post(f"{PROJECTS}/{project_id}/queries", json={"texts": queries})
    return project_id


def _wait(api: TestClient, run_id: int) -> dict[str, Any]:
    deadline = time.monotonic() + 10
    while True:
        run: dict[str, Any] = api.get(f"{CHECKS}/{run_id}").json()
        if run["status"] not in ACTIVE:
            return run
        assert time.monotonic() < deadline, "проверка не закончилась за 10 с"
        time.sleep(0.02)


def _run(api: TestClient, project_id: int) -> dict[str, Any]:
    response = api.post(f"{PROJECTS}/{project_id}/checks", json={})
    assert response.status_code == 201, response.text
    return _wait(api, response.json()["id"])


class TestRunApi:
    def test_full_run(
        self,
        api: TestClient,
        jsonseo_responses: JsonSeoResponses,
        jsonseo_fixture: FixtureLoader,
        jsonseo_calls: list[tuple[str, dict[str, str], str]],
    ) -> None:
        jsonseo_responses["/yandex"] = jsonseo_fixture("yandex_all_ai_ads")
        project_id = _project(api, ["купить ноутбук", "ноутбук"], ("desktop", "mobile"))

        run = _run(api, project_id)

        assert run["status"] == "done"
        assert run["tasks_total"] == run["tasks_done"] == 4
        assert run["tasks_failed"] == 0
        # Страница 0,01 + ИИ-ответ 0,01 + страница с рекламой 0,002 — за каждую задачу.
        assert Decimal(run["actual_cost"]) == Decimal("0.088")
        assert Decimal(run["estimate_low"]) <= Decimal(run["actual_cost"])
        assert Decimal(run["actual_cost"]) <= Decimal(run["estimate_high"])
        search_calls = [params for path, params, _ in jsonseo_calls if path == "/yandex"]
        assert len(search_calls) == 4
        assert {params["device"] for params in search_calls} == {"desktop", "mobile"}
        assert all(params["pages"] == "3" and params["region"] == "213" for params in search_calls)

        positions = api.get(f"{PROJECTS}/{project_id}/positions").json()
        assert len(positions) == 4
        first = positions[0]
        assert first["organic_position"] == 2
        assert first["actual_position"] == 5
        assert first["url"] == "https://www.my-site.example/notebooks/"
        assert first["cited_in_ai"] is True
        assert first["has_ai_answer"] is True
        assert first["has_previous"] is False
        assert first["change"] is None

        runs = api.get(f"{PROJECTS}/{project_id}/checks").json()
        assert [item["id"] for item in runs] == [run["id"]]
        assert api.get(f"{CHECKS}/current").json() is None

    def test_change_between_runs(
        self, api: TestClient, jsonseo_responses: JsonSeoResponses
    ) -> None:
        project_id = _project(api, ["запрос"])
        jsonseo_responses["/yandex"] = _serp(["a.example", "b.example", "my-site.example"])
        _run(api, project_id)
        jsonseo_responses["/yandex"] = _serp(["my-site.example", "a.example"])
        _run(api, project_id)

        (position,) = api.get(f"{PROJECTS}/{project_id}/positions").json()

        assert position["organic_position"] == 1
        assert position["previous_position"] == 3
        assert position["change"] == 2

    def test_not_found_then_found(
        self, api: TestClient, jsonseo_responses: JsonSeoResponses
    ) -> None:
        project_id = _project(api, ["запрос"])
        jsonseo_responses["/yandex"] = _serp(["a.example"])
        _run(api, project_id)
        jsonseo_responses["/yandex"] = _serp(["my-site.example"])
        _run(api, project_id)

        (position,) = api.get(f"{PROJECTS}/{project_id}/positions").json()

        assert position["has_previous"] is True
        assert position["previous_position"] is None
        assert position["change"] is None

    def test_no_funds_stops_and_resumes(
        self, api: TestClient, jsonseo_responses: JsonSeoResponses
    ) -> None:
        project_id = _project(api, ["a", "b", "c"])
        jsonseo_responses["/yandex"] = JsonSeoInsufficientFundsError(
            "На балансе jsonseo недостаточно средств", upstream_status=402
        )

        stopped = _run(api, project_id)

        assert stopped["status"] == "stopped"
        assert "недостаточно средств" in stopped["error"]
        assert stopped["tasks_done"] == 0

        jsonseo_responses["/yandex"] = _serp(["my-site.example"])
        response = api.post(f"{CHECKS}/{stopped['id']}/resume")
        assert response.status_code == 200, response.text
        resumed = _wait(api, stopped["id"])

        assert resumed["status"] == "done"
        assert resumed["tasks_done"] == 3
        assert resumed["error"] is None
        again = api.post(f"{CHECKS}/{stopped['id']}/resume")
        assert again.status_code == 409

    def test_failed_tasks_retried_on_resume(
        self, api: TestClient, jsonseo_responses: JsonSeoResponses
    ) -> None:
        project_id = _project(api, ["a", "b"])
        jsonseo_responses["/yandex"] = JsonSeoUnavailableError("Недоступен", upstream_status=503)

        failed = _run(api, project_id)

        assert failed["status"] == "done"
        assert failed["tasks_failed"] == 2
        assert Decimal(failed["actual_cost"]) == 0

        jsonseo_responses["/yandex"] = _serp(["my-site.example"])
        assert api.post(f"{CHECKS}/{failed['id']}/resume").status_code == 200
        retried = _wait(api, failed["id"])

        assert (retried["tasks_done"], retried["tasks_failed"]) == (2, 0)
        assert api.post(f"{CHECKS}/{failed['id']}/resume").status_code == 409

    def test_not_enough_money(self, api: TestClient, jsonseo_responses: JsonSeoResponses) -> None:
        project_id = _project(api, ["a", "b"])
        jsonseo_responses["/balance"] = {"balance": 0.01, "currency": "RUB"}

        response = api.post(f"{PROJECTS}/{project_id}/checks", json={})

        assert response.status_code == 402
        assert "Не хватает денег" in response.json()["detail"]
        assert api.get(f"{PROJECTS}/{project_id}/checks").json() == []

    def test_nothing_to_check(self, api: TestClient) -> None:
        project_id = _project(api, [])

        response = api.post(f"{PROJECTS}/{project_id}/checks", json={})

        assert response.status_code == 422

    def test_events_stream(self, api: TestClient, jsonseo_responses: JsonSeoResponses) -> None:
        jsonseo_responses["/yandex"] = _serp(["my-site.example"])
        project_id = _project(api, ["a"])
        run = _run(api, project_id)

        with api.stream("GET", f"{CHECKS}/{run['id']}/events") as response:
            body = "".join(response.iter_text())

        assert response.headers["content-type"].startswith("text/event-stream")
        assert body.startswith("event: progress\ndata: ")
        assert '"status":"done"' in body

    def test_unknown_run(self, api: TestClient) -> None:
        assert api.get(f"{CHECKS}/999").status_code == 404
        assert api.get(f"{CHECKS}/999/events").status_code == 404
        assert api.post(f"{CHECKS}/999/stop").status_code == 404


# --- Движок напрямую: остановка, занятость, прерывание ---


class _SlowClient:
    """Поисковик, который отвечает только после разрешения теста."""

    engine = SearchEngine.YANDEX

    def __init__(self) -> None:
        self.release = asyncio.Event()
        self.started = asyncio.Event()

    async def search(self, request: SearchRequest) -> SerpPage:
        self.started.set()
        await self.release.wait()
        card = SerpCard(
            actual_position=1,
            organic_position=1,
            card_type=CardType.ORGANIC,
            url="https://my-site.example/",
            domain="my-site.example",
        )
        return SerpPage(
            engine=self.engine, request=request, cards=(card,), pages_paid=1, exhausted=True
        )


@pytest.fixture
async def session_factory(
    migrated_settings: Settings,
) -> AsyncIterator[Factory]:
    engine = create_engine(migrated_settings)
    try:
        yield create_session_factory(engine)
    finally:
        await engine.dispose()


async def _seed_run(factory: async_sessionmaker[AsyncSession], tasks: int) -> int:
    async with factory() as session:
        project = Project(name="Сайт", domain="my-site.example", mirrors=[])
        profile = CheckProfile(
            project=project,
            name="p",
            engine=SearchEngine.YANDEX,
            device=Device.DESKTOP,
            region_id=213,
            region_name="Москва",
            depth_pages=1,
        )
        queries = [
            Query(project=project, text=f"q{i}", normalized_text=f"q{i}") for i in range(tasks)
        ]
        session.add_all([profile, *queries])
        await session.flush()
        run = CheckRun(
            project_id=project.id,
            run_type=CheckRunType.MANUAL,
            estimate_low=Decimal(0),
            estimate_high=Decimal(1),
            tasks_total=tasks,
        )
        session.add(run)
        await session.flush()
        session.add_all(
            CheckTask(
                run_id=run.id,
                query_id=query.id,
                profile_id=profile.id,
                depth_pages=1,
                ai=False,
                ads=False,
            )
            for query in queries
        )
        await session.commit()
        return run.id


async def _get_run(factory: async_sessionmaker[AsyncSession], run_id: int) -> CheckRun:
    async with factory() as session:
        run = await session.get(CheckRun, run_id)
        assert run is not None
        return run


class TestRunner:
    async def test_stop_and_busy(self, session_factory: Factory) -> None:
        slow = _SlowClient()
        runner = CheckRunner(session_factory, lambda _engine: slow, concurrency=1)
        run_id = await _seed_run(session_factory, tasks=3)

        runner.start(run_id)
        await slow.started.wait()
        assert runner.busy
        assert runner.current_run_id == run_id
        with pytest.raises(ConflictError):
            runner.start(run_id)
        assert runner.request_stop(run_id)
        slow.release.set()
        await runner.wait()

        run = await _get_run(session_factory, run_id)
        assert run.status is CheckRunStatus.STOPPED
        assert run.error == STOPPED_BY_USER
        assert run.tasks_done == 1  # начатая задача доделана, остальные не начаты
        assert not runner.busy

    async def test_shutdown_interrupts(self, session_factory: Factory) -> None:
        slow = _SlowClient()
        runner = CheckRunner(session_factory, lambda _engine: slow)
        run_id = await _seed_run(session_factory, tasks=2)

        runner.start(run_id)
        await slow.started.wait()
        await runner.shutdown()

        run = await _get_run(session_factory, run_id)
        assert run.status is CheckRunStatus.INTERRUPTED
        assert run.error == INTERRUPTED_ON_EXIT

    async def test_recover(self, session_factory: Factory) -> None:
        run_id = await _seed_run(session_factory, tasks=1)
        async with session_factory() as session:
            run = await session.get(CheckRun, run_id)
            assert run is not None
            run.status = CheckRunStatus.RUNNING
            await session.commit()
        runner = CheckRunner(session_factory, lambda _engine: _SlowClient())

        assert await runner.recover() == 1
        assert (await _get_run(session_factory, run_id)).status is CheckRunStatus.INTERRUPTED

    async def test_snapshot_saved(self, session_factory: Factory) -> None:
        slow = _SlowClient()
        slow.release.set()
        runner = CheckRunner(session_factory, lambda _engine: slow)
        run_id = await _seed_run(session_factory, tasks=1)

        runner.start(run_id)
        await runner.wait()

        async with session_factory() as session:
            result = (await session.execute(select(PositionResult))).scalar_one()
            snapshot = (await session.execute(select(SerpSnapshot))).scalar_one()
        assert result.organic_position == 1
        assert result.site_urls == ["https://my-site.example/"]
        data = load_snapshot(snapshot.data)
        assert data["cards"][0]["domain"] == "my-site.example"
        assert data["request"]["device"] == "desktop"


def test_snapshot_roundtrip(jsonseo_fixture: FixtureLoader) -> None:
    request = SearchRequest(text="купить ноутбук", region=213, device=Device.DESKTOP, ai=True)
    response = SearchResponse.model_validate(copy.deepcopy(jsonseo_fixture("yandex_all_ai_ads")))
    page = to_serp_page(SearchEngine.YANDEX, request, response)

    data = load_snapshot(dump_snapshot(page))

    assert len(data["cards"]) == len(page.cards)
    assert page.ai_answer is not None
    assert data["ai_answer"]["markdown"] == page.ai_answer.markdown
    assert data["ads"][0]["slot"] == 1
