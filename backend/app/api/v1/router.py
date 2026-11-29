"""Сборка всех маршрутов API версии 1."""

from fastapi import APIRouter

from app.api.v1 import jsonseo, settings, system

api_router = APIRouter()
api_router.include_router(system.router)
api_router.include_router(jsonseo.router)
api_router.include_router(settings.router)
