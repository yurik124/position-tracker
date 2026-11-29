"""Схемы ответов API jsonseo.ru (сверено с https://jsonseo.ru/docs, 29.11.2026).

Схемы терпимы к изменениям API: почти все поля необязательны, неизвестные
поля сохраняются (``extra="allow"``) — ничего из ответа не теряется.
Имена полей — как в API (camelCase задан через ``alias``).
"""

from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class ApiModel(BaseModel):
    """Базовая модель ответа: неизменяемая, неизвестные поля сохраняются."""

    model_config = ConfigDict(extra="allow", populate_by_name=True, frozen=True)


# --- Перечисления параметров ---


class Device(StrEnum):
    """Устройство для выдачи (``device`` в /yandex и /google)."""

    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"  # только Яндекс


class WordstatDevice(StrEnum):
    """Устройство в Вордстате: у мобильных своё имя — ``phone``."""

    DESKTOP = "desktop"
    PHONE = "phone"
    TABLET = "tablet"


class WordstatKind(StrEnum):
    """Вид частотности Вордстата."""

    BASE = "base"  # Частота
    PHRASE = "phrase"  # "Частота"
    EXACT = "exact"  # "!Частота"
    SUPEREXACT = "superexact"


class GraphType(StrEnum):
    """Шаг ряда динамики Вордстата."""

    MONTH = "month"
    WEEK = "week"
    DAY = "day"


class CardType(StrEnum):
    """Тип карточки выдачи при ``all=1``."""

    ORGANIC = "organic"
    AD = "ad"
    AI = "ai"
    BLOCK = "block"


# --- Баланс ---


class BalanceResponse(ApiModel):
    """Ответ /balance."""

    balance: Decimal
    currency: str = "RUB"


# --- Выдача ---


class SerpItem(ApiModel):
    """Элемент ``results`` выдачи.

    Без ``all=1`` — только органика. С ``all=1`` — все карточки по порядку,
    тип в поле ``type`` (у колдунщиков может не быть ``url``).
    """

    url: str | None = None
    domain: str | None = None
    title: str | None = None
    passage: str | None = None
    breadcrumbs: JsonValue = None
    type: str | None = None
    name: str | None = None
    subtype: str | None = None
    slot: str | None = None
    label: str | None = None

    @property
    def card_type(self) -> CardType:
        """Тип карточки; без ``all=1`` поле ``type`` не приходит — значит, органика."""
        if self.type is None:
            return CardType.ORGANIC
        try:
            return CardType(self.type)
        except ValueError:
            return CardType.BLOCK


class AiSource(ApiModel):
    """Источник ИИ-ответа."""

    id: JsonValue = None
    url: str | None = None
    domain: str | None = None
    title: str | None = None
    description: str | None = None
    citations: JsonValue = None


class AiAnswer(ApiModel):
    """ИИ-ответ (``aiAnswer`` при ``ai=1``)."""

    markdown: str | None = None
    sources: list[AiSource] = Field(default_factory=list)
    follow_ups: list[JsonValue] = Field(default_factory=list, alias="followUps")


class AdItem(ApiModel):
    """Рекламное объявление (``ads`` при ``ads=1``)."""

    slot: str | None = None
    page: int | None = None
    domain: str | None = None
    url: str | None = None
    display_url: str | None = Field(default=None, alias="displayUrl")
    title: str | None = None
    description: str | None = None
    label: str | None = None
    format: str | None = None
    price: JsonValue = None
    shop: JsonValue = None
    image: JsonValue = None
    sitelinks: JsonValue = None


class SearchResponse(ApiModel):
    """Ответ /yandex и /google (поля, которых нет у одной из ПС, — ``None``)."""

    pages: int = 0
    exhausted: bool = False
    exhausted_reason: str | None = None  # только Google
    break_domain_hit: bool | None = Field(default=None, alias="breakDomainHit")
    found: int | None = None  # только Яндекс
    found_human: str | None = None
    lr: int | None = None  # регион Яндекса
    region: JsonValue = None  # регион Google
    query: str | None = None
    raw_query: str | None = Field(default=None, alias="rawQuery")
    reqid: str | None = None
    results: list[SerpItem] = Field(default_factory=list)
    ai_answer: AiAnswer | None = Field(default=None, alias="aiAnswer")
    ads: list[AdItem] | None = None


# --- Подсказки и регионы ---


class SuggestResponse(ApiModel):
    """Ответ /yandex/suggest и /google/suggest."""

    query: str | None = None
    results: list[str] = Field(default_factory=list)
    lr: int | None = None


class YandexRegion(ApiModel):
    """Регион Яндекса (``lr``)."""

    id: int
    name: str
    subname: str | None = None
    lat: float | None = None
    lon: float | None = None


class YandexRegionsResponse(ApiModel):
    """Ответ /yandex/regions."""

    regions: list[YandexRegion] = Field(default_factory=list)


class GoogleRegion(ApiModel):
    """Регион Google (с готовым ``uule``)."""

    id: int
    name: str
    subname: str | None = None
    type: str | None = None
    type_name: str | None = None
    canonical_name: str | None = None
    uule: str | None = None
    lat: float | None = None
    lon: float | None = None


class GoogleRegionsResponse(ApiModel):
    """Ответ /google/regions."""

    regions: list[GoogleRegion] = Field(default_factory=list)


# --- Вордстат ---


class WordstatPhrase(ApiModel):
    """Фраза Вордстата и её показы."""

    text: str
    value: int


class WordstatLists(ApiModel):
    """Списки /wordstat: популярные и похожие запросы."""

    popular: list[WordstatPhrase] = Field(default_factory=list)
    associations: list[WordstatPhrase] = Field(default_factory=list)


class WordstatResponse(ApiModel):
    """Ответ /wordstat. При ошибке в операторах — пустые списки и ``error``."""

    text: str | None = None
    results: WordstatLists = Field(default_factory=WordstatLists)
    error: str | None = None


class FrequencyValue(ApiModel):
    """Результат /wordstat/frequency."""

    total_value: int = Field(default=0, alias="totalValue")


class FrequencyResponse(ApiModel):
    """Ответ /wordstat/frequency. При ошибке синтаксиса ``totalValue`` = 0 и ``error``."""

    text: str | None = None
    results: FrequencyValue = Field(default_factory=FrequencyValue)
    error: str | None = None


class GraphPoint(ApiModel):
    """Точка ряда /wordstat/graph."""

    date: str
    absolute: int
    relative: float | None = None


class GraphSeries(ApiModel):
    """Ряд /wordstat/graph."""

    graph: list[GraphPoint] = Field(default_factory=list)


class GraphResponse(ApiModel):
    """Ответ /wordstat/graph."""

    type: str | None = None
    results: GraphSeries = Field(default_factory=GraphSeries)
    error: str | None = None
