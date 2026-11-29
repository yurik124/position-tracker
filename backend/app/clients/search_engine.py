"""Общий интерфейс поисковых систем и модель выдачи, не зависящая от поставщика API.

Сервисы работают только с этими типами. Перевод ответа конкретного API
(сейчас — jsonseo.ru) в ``SerpPage`` делают реализации ``SearchEngineClient``.
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol


class Device(StrEnum):
    """Устройство для выдачи."""

    DESKTOP = "desktop"
    MOBILE = "mobile"
    TABLET = "tablet"  # только Яндекс


class CardType(StrEnum):
    """Тип карточки выдачи при ``all=1``."""

    ORGANIC = "organic"
    AD = "ad"
    AI = "ai"
    BLOCK = "block"


class SearchEngine(StrEnum):
    """Поисковая система."""

    YANDEX = "yandex"
    GOOGLE = "google"


@dataclass(frozen=True, slots=True)
class SearchRequest:
    """Запрос выдачи, одинаковый для всех ПС.

    Args:
        text: Поисковый запрос.
        region: Регион: ``lr`` для Яндекса, ID региона Google.
        device: Устройство (передаётся всегда явно).
        pages: Глубина — число страниц по 10 результатов (1–20).
        ai: Запросить ИИ-ответ.
        ads: Запросить рекламу.
        break_domain: Остановиться на этом домене («экономный режим»).
        zone: Доменная зона ПС (``ru``, ``com`` …).
        language: Язык интерфейса (``hl``, только Google).
        country: Страна (``gl``, только Google).
        uule: Точное местоположение (только Google).
    """

    text: str
    region: int | None
    device: Device
    pages: int = 1
    ai: bool = False
    ads: bool = False
    break_domain: str | None = None
    zone: str | None = None
    language: str | None = None
    country: str | None = None
    uule: str | None = None


@dataclass(frozen=True, slots=True)
class SerpCard:
    """Карточка выдачи.

    Args:
        actual_position: Позиция среди всех карточек (с рекламой, колдунщиками).
        organic_position: Позиция среди органики; ``None`` — не органика.
        card_type: Тип карточки.
        url: Адрес (у колдунщиков может не быть).
        domain: Домен.
        title: Заголовок сниппета.
        passage: Текст сниппета.
        name: Название колдунщика / блока.
        subtype: Подтип колдунщика.
        slot: Номер объявления (у рекламы; подробности — в ``SerpPage.ads``).
        extra: Прочие поля ответа (рейтинг, цена, дата…).
    """

    actual_position: int
    organic_position: int | None
    card_type: CardType
    url: str | None
    domain: str | None
    title: str | None = None
    passage: str | None = None
    name: str | None = None
    subtype: str | None = None
    slot: int | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AiSourceData:
    """Источник ИИ-ответа."""

    url: str | None
    domain: str | None
    title: str | None = None


@dataclass(frozen=True, slots=True)
class AiAnswerData:
    """ИИ-ответ: текст, источники, уточняющие вопросы."""

    markdown: str
    sources: tuple[AiSourceData, ...] = ()
    follow_ups: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class AdData:
    """Рекламное объявление.

    Args:
        page: Страница выдачи, считая с нуля.
        slot: Номер объявления.
    """

    page: int | None
    slot: int | None
    domain: str | None
    url: str | None
    title: str | None
    description: str | None
    display_url: str | None = None
    format: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class SerpPage:
    """Выдача по одному запросу (все запрошенные страницы).

    Args:
        engine: Поисковая система.
        request: Запрос, по которому получена выдача.
        cards: Карточки по порядку.
        pages_paid: Сколько страниц оплачено (из ответа API).
        exhausted: Выдача закончилась раньше запрошенной глубины.
        break_domain_hit: Поиск остановлен на ``break_domain``.
        ai_answer: ИИ-ответ, если пришёл.
        ads: Реклама (пустой кортеж — не запрашивали или нет).
        raw: Исходный ответ API (для снимка выдачи).
    """

    engine: SearchEngine
    request: SearchRequest
    cards: tuple[SerpCard, ...]
    pages_paid: int
    exhausted: bool
    break_domain_hit: bool = False
    ai_answer: AiAnswerData | None = None
    ads: tuple[AdData, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def organic(self) -> tuple[SerpCard, ...]:
        """Только органические карточки."""
        return tuple(card for card in self.cards if card.organic_position is not None)

    @property
    def pages_with_ads(self) -> int:
        """Сколько страниц содержали рекламу (за каждую — доплата)."""
        return len({ad.page for ad in self.ads})


class SearchEngineClient(Protocol):
    """Клиент поисковой системы: запрос → выдача."""

    engine: SearchEngine

    async def search(self, request: SearchRequest) -> SerpPage:
        """Получает выдачу.

        Raises:
            JsonSeoError: Ошибка API (подклассы — по причине).
        """
        ...
