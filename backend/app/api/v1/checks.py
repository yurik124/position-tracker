"""Маршруты проверок позиций: оценка стоимости, запуски, ход проверки."""

from fastapi import APIRouter

from app.api.deps import JsonSeoClientDep, SessionDep
from app.schemas.checks import CheckEstimateOut, CheckTarget
from app.services.checks import planning

router = APIRouter(tags=["Проверки"])


@router.post("/projects/{project_id}/checks/estimate", summary="Оценить стоимость проверки")
async def estimate(
    session: SessionDep, client: JsonSeoClientDep, project_id: int, payload: CheckTarget
) -> CheckEstimateOut:
    """Стоимость «от — до» по статьям и профилям, баланс и хватит ли его (бесплатно)."""
    return await planning.estimate(session, client, project_id, payload)
