"""Сборка всех маршрутов API версии 1."""

from fastapi import APIRouter

from app.api.v1 import (
    checks,
    features,
    imports,
    jsonseo,
    profiles,
    projects,
    queries,
    settings,
    system,
)

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(jsonseo.router)
api_router.include_router(projects.router)
api_router.include_router(profiles.router)
api_router.include_router(queries.router)
api_router.include_router(imports.router)
api_router.include_router(checks.router)
api_router.include_router(features.router)
api_router.include_router(settings.router)
