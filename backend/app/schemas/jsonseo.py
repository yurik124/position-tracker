"""Схемы API программы для jsonseo: баланс, регионы, ключ API."""

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field

from app.clients.search_engine import SearchEngine
from app.core.secrets import SecretSource

RegionLang = Literal["ru", "en"]


class BalanceOut(BaseModel):
    """Баланс jsonseo."""

    balance: Decimal = Field(description="Остаток, ₽")
    currency: str = Field(description="Валюта")


class RegionOut(BaseModel):
    """Регион поисковой системы."""

    id: int = Field(description="ID региона: lr для Яндекса, ID Google")
    name: str = Field(description="Название")
    description: str | None = Field(default=None, description="Уточнение: область, страна")
    type_name: str | None = Field(default=None, description="Тип (город, страна…), Google")
    uule: str | None = Field(default=None, description="Код местоположения, Google")


class RegionSearchResponse(BaseModel):
    """Результат поиска регионов."""

    engine: SearchEngine = Field(description="Поисковая система")
    query: str = Field(description="Строка поиска (нормализованная)")
    regions: list[RegionOut] = Field(description="Найденные регионы, до 30")
    cached: bool = Field(description="Ответ взят из кэша (jsonseo не вызывался)")
    fetched_at: datetime = Field(description="Когда получены данные от jsonseo (UTC)")


class ApiKeyStatus(BaseModel):
    """Состояние ключа API jsonseo (сам ключ не отдаётся)."""

    configured: bool = Field(description="Ключ задан")
    source: SecretSource | None = Field(
        default=None, description="Где хранится: keyring или env (.env)"
    )
    masked: str | None = Field(default=None, description="Маска ключа: abcd…wxyz")


class ApiKeyIn(BaseModel):
    """Новый ключ API jsonseo."""

    key: str = Field(min_length=1, max_length=512, description="Ключ из личного кабинета")


class ApiKeySaved(ApiKeyStatus):
    """Ключ проверен и сохранён."""

    balance: BalanceOut = Field(description="Баланс, полученный при проверке ключа")
