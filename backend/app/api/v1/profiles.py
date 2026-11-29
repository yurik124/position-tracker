"""Маршруты отдельного профиля проверки: изменение и удаление."""

from fastapi import APIRouter, status

from app.api.deps import SessionDep
from app.schemas.profiles import ProfileIn, ProfileOut
from app.services import profiles as profiles_service

router = APIRouter(prefix="/profiles", tags=["Проекты"])


@router.put("/{profile_id}", summary="Изменить профиль")
async def update_profile(session: SessionDep, profile_id: int, payload: ProfileIn) -> ProfileOut:
    """Меняет настройки профиля."""
    return await profiles_service.update_profile(session, profile_id, payload)


@router.delete("/{profile_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить профиль")
async def delete_profile(session: SessionDep, profile_id: int) -> None:
    """Удаляет профиль; запросы остаются в проекте."""
    await profiles_service.delete_profile(session, profile_id)
