"""Служебные маршруты: ``/health`` и ``/version``."""

from fastapi import APIRouter

from app.schemas.system import HealthResponse, VersionResponse
from app.services import system as system_service

router = APIRouter(tags=["Служебное"])


@router.get("/health", summary="Проверка состояния сервера")
def health() -> HealthResponse:
    """Возвращает ``{"status": "ok"}``, если сервер работает."""
    return system_service.get_health()


@router.get("/version", summary="Версия приложения")
def version() -> VersionResponse:
    """Возвращает название и версию приложения."""
    return system_service.get_version()
