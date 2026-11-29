"""Схемы API проектов."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.constants import PROJECT_MAX_MIRRORS
from app.models.project import DOMAIN_MAX_LENGTH, PROJECT_NAME_MAX_LENGTH


class ProjectIn(BaseModel):
    """Данные проекта для создания и изменения.

    Домен и зеркала можно вводить как угодно (``https://www.Пример.рф/``) —
    сервер приведёт их к виду ``xn--e1afmkfd.xn--p1ai``.
    """

    name: str = Field(
        min_length=1, max_length=PROJECT_NAME_MAX_LENGTH, description="Название проекта"
    )
    domain: str = Field(min_length=1, max_length=DOMAIN_MAX_LENGTH, description="Домен сайта")
    mirrors: list[str] = Field(
        default_factory=list,
        max_length=PROJECT_MAX_MIRRORS,
        description="Зеркала: другие домены того же сайта",
    )
    include_subdomains: bool = Field(
        default=False, description="Засчитывать поддомены (www засчитывается всегда)"
    )


class ProjectOut(BaseModel):
    """Проект со счётчиками."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(description="Название проекта")
    domain: str = Field(description="Домен (нормализованный, punycode)")
    mirrors: list[str] = Field(description="Зеркала (нормализованные)")
    include_subdomains: bool = Field(description="Засчитывать поддомены")
    created_at: datetime = Field(description="Когда создан (UTC)")
    profiles_count: int = Field(description="Число профилей проверки")
    queries_count: int = Field(description="Число запросов")
