"""Сборка всех маршрутов API версии 1."""

from fastapi import APIRouter

from app.api.v1 import features, jsonseo, profiles, projects, settings, system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(jsonseo.router)
api_router.include_router(projects.router)
api_router.include_router(profiles.router)
api_router.include_router(features.router)
api_router.include_router(settings.router)
