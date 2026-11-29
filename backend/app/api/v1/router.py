"""Сборка всех маршрутов API версии 1."""

from fastapi import APIRouter

from app.api.v1 import system

api_router = APIRouter()
api_router.include_router(system.router)
