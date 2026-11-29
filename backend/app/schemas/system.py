"""Схемы служебных ответов API: состояние сервера и версия."""

from typing import Literal

from pydantic import BaseModel, Field

HealthStatus = Literal["ok", "error"]


class HealthResponse(BaseModel):
    """Ответ проверки состояния сервера."""

    status: HealthStatus = Field(description="Общее состояние")
    database: HealthStatus = Field(description="Доступность БД")


class VersionResponse(BaseModel):
    """Название и версия приложения."""

    name: str = Field(description="Название приложения")
    version: str = Field(description="Версия по SemVer")
