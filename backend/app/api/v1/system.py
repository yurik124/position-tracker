"""Служебные маршруты: ``/health`` и ``/version``."""

from fastapi import APIRouter

from app.api.deps import SessionDep
from app.schemas.system import HealthResponse, VersionResponse
from app.services import system as system_service

router = APIRouter(tags=["Служебное"])


@router.get("/health", summary="Проверка состояния сервера и БД")
async def health(session: SessionDep) -> HealthResponse:
    """Возвращает состояние сервера и доступность БД."""
    return await system_service.get_health(session)


@router.get("/version", summary="Версия приложения")
def version() -> VersionResponse:
    """Возвращает название и версию приложения."""
    return system_service.get_version()
