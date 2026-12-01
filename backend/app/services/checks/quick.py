"""Быстрая проверка одного запроса: оценка, выполнение, история, просмотр выдачи."""

import logging
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.search_engine import SearchRequest
from app.core.exceptions import AppError, InvalidInputError, NotFoundError
from app.db.types import utc_now
from app.models import QuickCheck
from app.repositories import queries as queries_repository
from app.repositories import quick_checks as quick_repository
from app.schemas.quick_checks import (
    AdOut,
    AiAnswerOut,
    AiSourceOut,
    QuickCheckIn,
    QuickCheckOut,
    QuickCheckSummary,
    QuickEstimateOut,
    SerpCardOut,
)
from app.services import account as account_service
from app.services.checks.cost import (
    CostEstimate,
    SerpBatch,
    actual_serp_cost,
    estimate_check,
    format_rub,
)
from app.services.checks.planning import range_out
from app.services.checks.runner import SearchClientFactory
from app.services.checks.runs import NotEnoughMoneyError
from app.services.checks.snapshot import (
    SNAPSHOT_FORMAT_VERSION,
    dump_snapshot,
    load_snapshot,
    snapshot_dict,
)
from app.services.profiles import unsupported_device_message
from app.services.projects import require_project
from app.services.queries import normalize_query_text
from app.services.serp.positions import SiteMatcher, find_site

logger = logging.getLogger(__name__)

# Сколько последних быстрых проверок показывать.
QUICK_LIST_LIMIT = 50


def _estimate(data: QuickCheckIn) -> CostEstimate:
    """Стоимость одного запроса с выбранными модулями.

    Raises:
        InvalidInputError: ПС не поддерживает устройство.
    """
    unsupported = unsupported_device_message(data.engine, data.device)
    if unsupported:
        raise InvalidInputError(unsupported)
    return estimate_check([SerpBatch(queries=1, pages=data.depth_pages, ai=data.ai, ads=data.ads)])


async def estimate_quick(
    session: AsyncSession, client: JsonSeoClient, project_id: int, data: QuickCheckIn
) -> QuickEstimateOut:
    """Стоимость быстрой проверки и баланс (баланс — бесплатно).

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: ПС не поддерживает устройство.
    """
    await require_project(session, project_id)
    cost = _estimate(data).total
    balance = balance_error = None
    try:
        balance = (await account_service.get_balance(client)).balance
    except AppError as exc:
        balance_error = exc.message
    return QuickEstimateOut(
        cost=range_out(cost),
        balance=balance,
        balance_error=balance_error,
        affordable=None if balance is None else cost.high <= balance,
    )


def _view(
    data: dict[str, Any], site: SiteMatcher
) -> tuple[list[SerpCardOut], AiAnswerOut | None, list[AdOut]]:
    """Выдача из снимка для просмотра: карточки, ИИ-ответ, реклама с пометкой сайта."""
    cards = [
        SerpCardOut(
            actual_position=card["actual_position"],
            organic_position=card.get("organic_position"),
            card_type=str(card.get("card_type")),
            url=card.get("url"),
            domain=card.get("domain"),
            title=card.get("title"),
            passage=card.get("passage"),
            name=card.get("name"),
            is_site=site.matches(card.get("url") or card.get("domain")),
        )
        for card in data.get("cards", [])
    ]
    ai_data = data.get("ai_answer")
    ai_answer = None
    if ai_data:
        ai_answer = AiAnswerOut(
            markdown=ai_data.get("markdown", ""),
            sources=[
                AiSourceOut(
                    url=source.get("url"),
                    domain=source.get("domain"),
                    title=source.get("title"),
                    is_site=site.matches(source.get("url") or source.get("domain")),
                )
                for source in ai_data.get("sources", [])
            ],
        )
    ads = [
        AdOut(
            page=ad.get("page"),
            slot=ad.get("slot"),
            domain=ad.get("domain"),
            url=ad.get("url"),
            title=ad.get("title"),
            description=ad.get("description"),
            is_site=site.matches(ad.get("url") or ad.get("domain")),
        )
        for ad in data.get("ads", [])
    ]
    return cards, ai_answer, ads


def _summary(check: QuickCheck) -> QuickCheckSummary:
    """Проверка → строка списка."""
    return QuickCheckSummary(
        id=check.id,
        checked_at=check.checked_at,
        text=check.text,
        engine=check.engine,
        device=check.device,
        region_name=check.region_name,
        depth_pages=check.depth_pages,
        cost=check.cost,
        organic_position=check.organic_position,
        actual_position=check.actual_position,
        url=check.url,
    )


async def _out(session: AsyncSession, check: QuickCheck, data: dict[str, Any]) -> QuickCheckOut:
    """Проверка с выдачей и признаком «запрос уже отслеживается»."""
    project = await require_project(session, check.project_id)
    site = SiteMatcher.create(project.domain, project.mirrors, project.include_subdomains)
    cards, ai_answer, ads = _view(data, site)
    tracked = await queries_repository.find_by_normalized(
        session, check.project_id, [normalize_query_text(check.text)]
    )
    return QuickCheckOut(
        **_summary(check).model_dump(),
        region_id=check.region_id,
        ai=check.ai,
        ads=check.ads,
        pages_paid=check.pages_paid,
        exhausted=check.exhausted,
        has_ai_answer=check.has_ai_answer,
        cited_in_ai=check.cited_in_ai,
        site_in_ads=check.site_in_ads,
        tracked=bool(tracked),
        cards=cards,
        ai_answer=ai_answer,
        advertisements=ads,
    )


async def run_quick(
    session: AsyncSession,
    client: JsonSeoClient,
    search_clients: SearchClientFactory,
    project_id: int,
    data: QuickCheckIn,
) -> QuickCheckOut:
    """Выполняет быструю проверку сразу и сохраняет её как разовую.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: ПС не поддерживает устройство.
        NotEnoughMoneyError: Баланса не хватает на худший случай.
        JsonSeoError, SecretNotSetError: Ошибка запроса к jsonseo.
    """
    project = await require_project(session, project_id)
    cost = _estimate(data).total
    balance = (await account_service.get_balance(client)).balance
    if cost.high > balance:
        msg = (
            f"Не хватает денег: проверка стоит до {format_rub(cost.high)}, "
            f"на балансе {format_rub(balance)}"
        )
        raise NotEnoughMoneyError(msg)
    request = SearchRequest(
        text=data.text.strip(),
        region=data.region_id,
        device=data.device,
        pages=data.depth_pages,
        ai=data.ai,
        ads=data.ads,
    )
    page = await search_clients(data.engine).search(request)
    site = SiteMatcher.create(project.domain, project.mirrors, project.include_subdomains)
    positions = find_site(page, site)
    check = QuickCheck(
        project_id=project_id,
        checked_at=utc_now(),
        text=request.text,
        engine=data.engine,
        device=data.device,
        region_id=data.region_id,
        region_name=data.region_name.strip(),
        depth_pages=data.depth_pages,
        ai=data.ai,
        ads=data.ads,
        cost=actual_serp_cost(page),
        organic_position=positions.organic_position,
        actual_position=positions.actual_position,
        url=positions.url,
        site_urls=[card.url for card in positions.site_cards if card.url],
        pages_paid=page.pages_paid,
        exhausted=page.exhausted,
        has_ai_answer=page.ai_answer is not None,
        cited_in_ai=positions.cited_in_ai,
        ads_count=len(page.ads),
        site_in_ads=positions.has_ads,
        format_version=SNAPSHOT_FORMAT_VERSION,
        snapshot=dump_snapshot(page),
    )
    session.add(check)
    await session.commit()
    logger.info(
        "Быстрая проверка «%s» (проект %s): позиция %s, стоимость %s",
        check.text,
        project_id,
        check.organic_position,
        format_rub(check.cost),
    )
    return await _out(session, check, snapshot_dict(page))


async def get_quick(session: AsyncSession, check_id: int) -> QuickCheckOut:
    """Быстрая проверка с выдачей.

    Raises:
        NotFoundError: Проверки нет.
    """
    check = await quick_repository.get(session, check_id)
    if check is None:
        raise NotFoundError(f"Быстрая проверка {check_id} не найдена")
    return await _out(session, check, load_snapshot(check.snapshot))


async def list_quick(session: AsyncSession, project_id: int) -> list[QuickCheckSummary]:
    """Последние быстрые проверки проекта (сначала новые).

    Raises:
        NotFoundError: Проекта нет.
    """
    await require_project(session, project_id)
    checks = await quick_repository.list_recent(session, project_id, QUICK_LIST_LIMIT)
    return [_summary(check) for check in checks]
