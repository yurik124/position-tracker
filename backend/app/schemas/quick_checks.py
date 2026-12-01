"""Схемы API быстрой проверки и просмотра выдачи."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.clients.search_engine import Device, SearchEngine
from app.core.constants import JSONSEO_MAX_PAGES, JSONSEO_MIN_PAGES
from app.models.check_profile import REGION_NAME_MAX_LENGTH
from app.models.query import QUERY_TEXT_MAX_LENGTH
from app.schemas.checks import CostRangeOut


class QuickCheckIn(BaseModel):
    """Параметры быстрой проверки одного запроса."""

    text: str = Field(min_length=1, max_length=QUERY_TEXT_MAX_LENGTH, description="Запрос")
    engine: SearchEngine = Field(description="Поисковая система")
    device: Device = Field(description="Устройство")
    region_id: int = Field(ge=0, description="Код региона в этой ПС")
    region_name: str = Field(
        min_length=1, max_length=REGION_NAME_MAX_LENGTH, description="Название региона"
    )
    depth_pages: int = Field(
        ge=JSONSEO_MIN_PAGES, le=JSONSEO_MAX_PAGES, description="Глубина, страниц"
    )
    ai: bool = Field(description="Запросить ИИ-ответ")
    ads: bool = Field(description="Запросить рекламу")


class QuickEstimateOut(BaseModel):
    """Стоимость быстрой проверки и баланс."""

    cost: CostRangeOut = Field(description="Стоимость «от — до»")
    balance: Decimal | None = Field(description="Баланс jsonseo; нет — не удалось узнать")
    balance_error: str | None = Field(description="Почему баланс неизвестен")
    affordable: bool | None = Field(description="Хватает ли баланса на худший случай")


class SerpCardOut(BaseModel):
    """Карточка выдачи по порядку."""

    actual_position: int = Field(description="Позиция среди всех карточек")
    organic_position: int | None = Field(description="Позиция среди органики")
    card_type: str = Field(description="organic, ad, ai, block")
    url: str | None
    domain: str | None
    title: str | None
    passage: str | None
    name: str | None = Field(description="Название колдунщика")
    is_site: bool = Field(description="Карточка сайта проекта")


class AiSourceOut(BaseModel):
    """Источник ИИ-ответа."""

    url: str | None
    domain: str | None
    title: str | None
    is_site: bool = Field(description="Источник — сайт проекта")


class AiAnswerOut(BaseModel):
    """ИИ-ответ поисковой системы."""

    markdown: str = Field(description="Текст ответа (Markdown)")
    sources: list[AiSourceOut] = Field(description="Источники")


class AdOut(BaseModel):
    """Рекламное объявление."""

    page: int | None = Field(description="Страница выдачи (с нуля)")
    slot: int | None = Field(description="Номер объявления")
    domain: str | None
    url: str | None
    title: str | None
    description: str | None
    is_site: bool = Field(description="Объявление сайта проекта")


class QuickCheckSummary(BaseModel):
    """Быстрая проверка в списке."""

    id: int
    checked_at: datetime = Field(description="Когда (UTC)")
    text: str
    engine: SearchEngine
    device: Device
    region_name: str
    depth_pages: int
    cost: Decimal = Field(description="Стоимость, ₽")
    organic_position: int | None
    actual_position: int | None
    url: str | None


class QuickCheckOut(QuickCheckSummary):
    """Быстрая проверка с полной выдачей."""

    region_id: int
    ai: bool
    ads: bool
    pages_paid: int = Field(description="Оплачено страниц")
    exhausted: bool = Field(description="Выдача закончилась раньше глубины")
    has_ai_answer: bool
    cited_in_ai: bool = Field(description="Сайт цитируется в ИИ-ответе")
    site_in_ads: bool = Field(description="Сайт есть в рекламе")
    tracked: bool = Field(description="Запрос уже отслеживается в проекте")
    cards: list[SerpCardOut] = Field(description="Выдача по порядку")
    ai_answer: AiAnswerOut | None = Field(description="ИИ-ответ")
    advertisements: list[AdOut] = Field(description="Реклама")
