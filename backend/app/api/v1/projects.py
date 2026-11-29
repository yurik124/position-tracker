"""Маршруты проектов и их профилей проверки."""

from fastapi import APIRouter, status

from app.api.deps import SessionDep
from app.schemas.profiles import ProfileBatchIn, ProfileBatchOut, ProfileIn, ProfileOut
from app.schemas.projects import ProjectIn, ProjectOut
from app.services import profiles as profiles_service
from app.services import projects as projects_service

router = APIRouter(prefix="/projects", tags=["Проекты"])


@router.get("", summary="Список проектов")
async def list_projects(session: SessionDep) -> list[ProjectOut]:
    """Все проекты по названию, с числом профилей и запросов."""
    return await projects_service.list_projects(session)


@router.post("", status_code=status.HTTP_201_CREATED, summary="Создать проект")
async def create_project(session: SessionDep, payload: ProjectIn) -> ProjectOut:
    """Создаёт проект; домен и зеркала нормализуются."""
    return await projects_service.create_project(session, payload)


@router.get("/{project_id}", summary="Проект")
async def get_project(session: SessionDep, project_id: int) -> ProjectOut:
    """Проект по ID."""
    return await projects_service.get_project(session, project_id)


@router.put("/{project_id}", summary="Изменить проект")
async def update_project(session: SessionDep, project_id: int, payload: ProjectIn) -> ProjectOut:
    """Меняет название, домен, зеркала и учёт поддоменов."""
    return await projects_service.update_project(session, project_id, payload)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Удалить проект")
async def delete_project(session: SessionDep, project_id: int) -> None:
    """Удаляет проект со всеми профилями, запросами, группами и тегами."""
    await projects_service.delete_project(session, project_id)


@router.get("/{project_id}/profiles", summary="Профили проекта")
async def list_profiles(session: SessionDep, project_id: int) -> list[ProfileOut]:
    """Профили проверки проекта с числом запросов."""
    return await profiles_service.list_profiles(session, project_id)


@router.post(
    "/{project_id}/profiles", status_code=status.HTTP_201_CREATED, summary="Создать профиль"
)
async def create_profile(session: SessionDep, project_id: int, payload: ProfileIn) -> ProfileOut:
    """Создаёт один профиль; пустое название — «Яндекс · ПК · Москва»."""
    return await profiles_service.create_profile(session, project_id, payload)


@router.post(
    "/{project_id}/profiles/batch",
    status_code=status.HTTP_201_CREATED,
    summary="Конструктор профилей",
)
async def create_profiles_batch(
    session: SessionDep, project_id: int, payload: ProfileBatchIn
) -> ProfileBatchOut:
    """Создаёт профили для всех сочетаний «регион × устройство», пропуская существующие."""
    return await profiles_service.create_profiles_batch(session, project_id, payload)
