"""Схемы служебных ответов API: состояние сервера и версия."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Ответ проверки состояния сервера."""

    status: Literal["ok"] = Field(description="Сервер работает")


class VersionResponse(BaseModel):
    """Название и версия приложения."""

    name: str = Field(description="Название приложения")
    version: str = Field(description="Версия по SemVer")
