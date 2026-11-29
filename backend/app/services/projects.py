"""Проекты: создание, изменение, удаление, нормализация доменов."""

import logging
import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, InvalidInputError, NotFoundError
from app.models import FeatureScope, Project
from app.repositories import feature_settings as feature_settings_repository
from app.repositories import profiles as profiles_repository
from app.repositories import projects as projects_repository
from app.repositories.projects import ProjectRow
from app.schemas.projects import ProjectIn, ProjectOut
from app.services.serp.positions import normalize_host

logger = logging.getLogger(__name__)

# Домен после нормализации: метки из латиницы, цифр и дефиса через точку (punycode).
_DOMAIN_RE = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)(\.(?!-)[a-z0-9-]{1,63}(?<!-))+$")


def normalize_domain(value: str) -> str:
    """Приводит домен или URL к виду для хранения: ``www.Пример.рф/`` → ``xn--e1afmkfd.xn--p1ai``.

    Args:
        value: Домен или адрес сайта.

    Returns:
        Нормализованный домен.

    Raises:
        InvalidInputError: Это не похоже на домен.
    """
    domain = normalize_host(value)
    if not _DOMAIN_RE.fullmatch(domain):
        msg = f"«{value.strip()}» не похоже на домен сайта (пример: example.ru)"
        raise InvalidInputError(msg)
    return domain


def normalize_mirrors(mirrors: list[str], domain: str) -> list[str]:
    """Нормализует зеркала, убирает дубли, пустые строки и сам домен.

    Args:
        mirrors: Зеркала, как их ввёл пользователь.
        domain: Нормализованный основной домен.

    Raises:
        InvalidInputError: Одно из зеркал не похоже на домен.
    """
    result: list[str] = []
    for mirror in mirrors:
        if not mirror.strip():
            continue
        normalized = normalize_domain(mirror)
        if normalized != domain and normalized not in result:
            result.append(normalized)
    return result


def _to_out(row: ProjectRow) -> ProjectOut:
    """Проект и счётчики → ответ API."""
    project, profiles_count, queries_count = row
    return ProjectOut(
        id=project.id,
        name=project.name,
        domain=project.domain,
        mirrors=list(project.mirrors),
        include_subdomains=project.include_subdomains,
        created_at=project.created_at,
        profiles_count=profiles_count,
        queries_count=queries_count,
    )


async def list_projects(session: AsyncSession) -> list[ProjectOut]:
    """Все проекты по названию."""
    return [_to_out(row) for row in await projects_repository.list_all(session)]


async def get_project(session: AsyncSession, project_id: int) -> ProjectOut:
    """Проект по ID.

    Raises:
        NotFoundError: Проекта нет.
    """
    row = await projects_repository.get_with_counts(session, project_id)
    if row is None:
        raise NotFoundError(f"Проект {project_id} не найден")
    return _to_out(row)


async def require_project(session: AsyncSession, project_id: int) -> Project:
    """Объект проекта для других сервисов.

    Raises:
        NotFoundError: Проекта нет.
    """
    project = await projects_repository.get(session, project_id)
    if project is None:
        raise NotFoundError(f"Проект {project_id} не найден")
    return project


async def _apply(
    session: AsyncSession, project: Project, data: ProjectIn, exclude_id: int | None
) -> None:
    """Проверяет данные и переносит их в объект проекта.

    Raises:
        InvalidInputError: Пустое название или неверный домен.
        ConflictError: Проект с таким названием уже есть.
    """
    name = data.name.strip()
    if not name:
        raise InvalidInputError("Укажите название проекта")
    if await projects_repository.name_taken(session, name, exclude_id):
        raise ConflictError(f"Проект «{name}» уже есть")
    domain = normalize_domain(data.domain)
    project.name = name
    project.domain = domain
    project.mirrors = normalize_mirrors(data.mirrors, domain)
    project.include_subdomains = data.include_subdomains


async def create_project(session: AsyncSession, data: ProjectIn) -> ProjectOut:
    """Создаёт проект.

    Raises:
        InvalidInputError: Пустое название или неверный домен.
        ConflictError: Проект с таким названием уже есть.
    """
    project = Project()
    await _apply(session, project, data, exclude_id=None)
    session.add(project)
    await session.commit()
    logger.info("Создан проект «%s» (%s)", project.name, project.domain)
    return await get_project(session, project.id)


async def update_project(session: AsyncSession, project_id: int, data: ProjectIn) -> ProjectOut:
    """Меняет проект.

    Raises:
        NotFoundError: Проекта нет.
        InvalidInputError: Пустое название или неверный домен.
        ConflictError: Другой проект с таким названием уже есть.
    """
    project = await require_project(session, project_id)
    await _apply(session, project, data, exclude_id=project_id)
    await session.commit()
    return await get_project(session, project_id)


async def delete_project(session: AsyncSession, project_id: int) -> None:
    """Удаляет проект со всеми профилями, запросами, группами и тегами.

    Raises:
        NotFoundError: Проекта нет.
    """
    project = await require_project(session, project_id)
    profile_ids = await profiles_repository.ids_for_project(session, project_id)
    group_ids = await projects_repository.group_ids(session, project_id)
    await feature_settings_repository.delete_for_scope(session, FeatureScope.PROJECT, [project_id])
    await feature_settings_repository.delete_for_scope(session, FeatureScope.PROFILE, profile_ids)
    await feature_settings_repository.delete_for_scope(session, FeatureScope.QUERY_GROUP, group_ids)
    await session.delete(project)
    await session.commit()
    logger.info("Удалён проект «%s»", project.name)
