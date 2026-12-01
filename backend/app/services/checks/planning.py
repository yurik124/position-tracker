"""Планирование проверки: какие запросы в каких профилях и с какими модулями; оценка стоимости."""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.core.exceptions import AppError
from app.core.features import Feature
from app.models import CheckProfile
from app.repositories import queries as queries_repository
from app.schemas.checks import CheckEstimateOut, CheckTarget, CostRangeOut, ProfileEstimateOut
from app.services import account as account_service
from app.services.checks.cost import CostEstimate, CostRange, SerpBatch, estimate_check
from app.services.features import load_flags
from app.services.projects import require_project
from app.services.queries import resolve_profiles


@dataclass(frozen=True, slots=True)
class PlannedProfile:
    """Профиль в проверке: запросы и модули, действующие для профиля.

    Args:
        profile: Профиль.
        ai: Запрашивать ИИ-ответ.
        ads: Запрашивать рекламу.
        query_ids: Запросы, проверяемые в профиле.
    """

    profile: CheckProfile
    ai: bool
    ads: bool
    query_ids: list[int]

    @property
    def batch(self) -> SerpBatch:
        """Пачка для оценки стоимости."""
        return SerpBatch(
            queries=len(self.query_ids),
            pages=self.profile.depth_pages,
            ai=self.ai,
            ads=self.ads,
        )


async def plan_check(
    session: AsyncSession, project_id: int, target: CheckTarget
) -> list[PlannedProfile]:
    """Составляет план проверки.

    Запрос проверяется только в тех профилях, к которым он привязан.
    Модули берутся с учётом наследования «глобально → проект → профиль».

    Args:
        session: Сессия БД.
        project_id: Проект.
        target: Запросы и профили (не заданы — все запросы и активные профили).

    Returns:
        Профили с запросами; профили без запросов не входят.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Профили не из этого проекта.
    """
    await require_project(session, project_id)
    profiles = await resolve_profiles(session, project_id, target.profile_ids)
    by_id = {profile.id: profile for profile in profiles}
    pairs = await queries_repository.pairs_for_profiles(
        session, project_id, list(by_id), target.query_ids
    )
    queries_by_profile: dict[int, list[int]] = {}
    for query_id, profile_id in pairs:
        queries_by_profile.setdefault(profile_id, []).append(query_id)
    plan: list[PlannedProfile] = []
    for profile_id, query_ids in queries_by_profile.items():
        flags = await load_flags(session, profile_id=profile_id)
        plan.append(
            PlannedProfile(
                profile=by_id[profile_id],
                ai=flags.is_enabled(Feature.AI_ANSWERS),
                ads=flags.is_enabled(Feature.ADS),
                query_ids=query_ids,
            )
        )
    return plan


def estimate_plan(plan: list[PlannedProfile]) -> CostEstimate:
    """Оценка стоимости плана (выключенные модули не входят)."""
    return estimate_check(item.batch for item in plan)


def range_out(value: CostRange) -> CostRangeOut:
    """Диапазон → ответ API."""
    return CostRangeOut(low=value.low, high=value.high)


async def estimate(
    session: AsyncSession, client: JsonSeoClient, project_id: int, target: CheckTarget
) -> CheckEstimateOut:
    """Оценивает проверку и сравнивает с балансом jsonseo.

    Баланс запрашивается бесплатно; если узнать его не удалось (нет ключа,
    jsonseo недоступен) — оценка всё равно возвращается, с причиной.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Профили не из этого проекта.
    """
    plan = await plan_check(session, project_id, target)
    cost = estimate_plan(plan)
    balance = balance_error = None
    try:
        balance = (await account_service.get_balance(client)).balance
    except AppError as exc:
        balance_error = exc.message
    profiles = [
        ProfileEstimateOut(
            profile_id=item.profile.id,
            name=item.profile.name,
            queries=len(item.query_ids),
            depth_pages=item.profile.depth_pages,
            ai=item.ai,
            ads=item.ads,
            cost=range_out(estimate_check([item.batch]).total),
        )
        for item in plan
    ]
    return CheckEstimateOut(
        tasks=sum(len(item.query_ids) for item in plan),
        queries=len({query_id for item in plan for query_id in item.query_ids}),
        profiles=profiles,
        positions=range_out(cost.positions),
        ai_answers=range_out(cost.ai_answers),
        ads=range_out(cost.ads),
        total=range_out(cost.total),
        balance=balance,
        balance_error=balance_error,
        affordable=None if balance is None else cost.affordable(balance),
    )
