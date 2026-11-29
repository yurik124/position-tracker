"""Оценка стоимости платных действий (раздел 7.1 инструкции) и фактическая стоимость.

Оценка — диапазон «от — до»:

- позиции: от 1 страницы (выдача кончилась / ``break_domain``) до полной глубины;
- ИИ-ответ: от 0 (ответ не пришёл — не списывают) до 1 на запрос;
- реклама: от 0 (рекламы нет) до каждой страницы с рекламой;
- частотность, сезонность, подсказки, Вордстат — точная сумма (за каждый запрос).

Выключенные модули в оценку не входят: их флаги просто ``False``.
"""

from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal

from app.clients.search_engine import SerpPage
from app.core.constants import (
    JSONSEO_MIN_PAGES,
    JSONSEO_PRICE_ADS_PAGE,
    JSONSEO_PRICE_AI_ANSWER,
    JSONSEO_PRICE_SERP_PAGE,
    JSONSEO_PRICE_WORDSTAT,
)

ZERO = Decimal(0)


@dataclass(frozen=True, slots=True)
class CostRange:
    """Диапазон стоимости, ₽."""

    low: Decimal = ZERO
    high: Decimal = ZERO

    def __add__(self, other: "CostRange") -> "CostRange":
        """Складывает диапазоны."""
        return CostRange(self.low + other.low, self.high + other.high)

    @classmethod
    def exact(cls, amount: Decimal) -> "CostRange":
        """Точная сумма (нижняя граница = верхней)."""
        return cls(amount, amount)

    @property
    def is_zero(self) -> bool:
        """Бесплатно."""
        return self.high == ZERO


@dataclass(frozen=True, slots=True)
class SerpBatch:
    """Пачка запросов выдачи с одинаковыми настройками (обычно — один профиль).

    Args:
        queries: Число запросов.
        pages: Глубина, страниц (1–20).
        ai: Модуль «ИИ-ответы» включён.
        ads: Модуль «Реклама» включён.
        ads_pages: Сколько страниц может содержать рекламу; по умолчанию — все.
    """

    queries: int
    pages: int
    ai: bool = False
    ads: bool = False
    ads_pages: int | None = None

    def __post_init__(self) -> None:
        """Проверяет числа: отрицательных запросов и пустой глубины не бывает."""
        if self.queries < 0:
            msg = "Число запросов не может быть отрицательным"
            raise ValueError(msg)
        if self.pages < JSONSEO_MIN_PAGES:
            msg = "Глубина — минимум 1 страница"
            raise ValueError(msg)


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """Оценка стоимости по статьям.

    Args:
        positions: Страницы выдачи.
        ai_answers: ИИ-ответы.
        ads: Реклама.
        frequency: Частотность Вордстата.
        seasonality: Динамика спроса.
        other: Подсказки, списки Вордстата и прочие запросы по 0,01 ₽.
    """

    positions: CostRange = field(default_factory=CostRange)
    ai_answers: CostRange = field(default_factory=CostRange)
    ads: CostRange = field(default_factory=CostRange)
    frequency: CostRange = field(default_factory=CostRange)
    seasonality: CostRange = field(default_factory=CostRange)
    other: CostRange = field(default_factory=CostRange)

    @property
    def total(self) -> CostRange:
        """Итого по всем статьям."""
        return (
            self.positions
            + self.ai_answers
            + self.ads
            + self.frequency
            + self.seasonality
            + self.other
        )

    def affordable(self, balance: Decimal) -> bool:
        """Хватает ли баланса на худший случай (верхнюю границу)."""
        return self.total.high <= balance


def _serp_batch_cost(batch: SerpBatch) -> tuple[CostRange, CostRange, CostRange]:
    """Стоимость пачки выдачи: позиции, ИИ-ответы, реклама."""
    queries = Decimal(batch.queries)
    positions = CostRange(
        low=queries * JSONSEO_MIN_PAGES * JSONSEO_PRICE_SERP_PAGE,
        high=queries * batch.pages * JSONSEO_PRICE_SERP_PAGE,
    )
    ai = CostRange(high=queries * JSONSEO_PRICE_AI_ANSWER) if batch.ai else CostRange()
    ads = CostRange()
    if batch.ads:
        ads_pages = min(batch.ads_pages or batch.pages, batch.pages)
        ads = CostRange(high=queries * ads_pages * JSONSEO_PRICE_ADS_PAGE)
    return positions, ai, ads


def estimate_check(
    batches: Iterable[SerpBatch],
    *,
    frequency_requests: int = 0,
    seasonality_requests: int = 0,
    other_requests: int = 0,
) -> CostEstimate:
    """Оценивает проверку позиций и сопутствующие запросы.

    Args:
        batches: Пачки запросов выдачи (по профилям).
        frequency_requests: Запросов частотности (запросы × включённые виды).
        seasonality_requests: Запросов динамики спроса.
        other_requests: Прочих запросов по 0,01 ₽ (подсказки, списки Вордстата).

    Returns:
        Оценка по статьям с итогом.
    """
    positions = ai_answers = ads = CostRange()
    for batch in batches:
        batch_positions, batch_ai, batch_ads = _serp_batch_cost(batch)
        positions += batch_positions
        ai_answers += batch_ai
        ads += batch_ads
    return CostEstimate(
        positions=positions,
        ai_answers=ai_answers,
        ads=ads,
        frequency=_wordstat_cost(frequency_requests),
        seasonality=_wordstat_cost(seasonality_requests),
        other=_wordstat_cost(other_requests),
    )


def _wordstat_cost(requests: int) -> CostRange:
    """Запросы по фиксированной цене 0,01 ₽ (Вордстат, подсказки)."""
    if requests < 0:
        msg = "Число запросов не может быть отрицательным"
        raise ValueError(msg)
    return CostRange.exact(Decimal(requests) * JSONSEO_PRICE_WORDSTAT)


def actual_serp_cost(page: SerpPage) -> Decimal:
    """Фактическая стоимость полученной выдачи по правилам списания jsonseo.

    Пустая выдача оплачивается как одна страница; ИИ-ответ — только если пришёл;
    реклама — за каждую страницу, где она была.

    Args:
        page: Полученная выдача.

    Returns:
        Списанная сумма, ₽.
    """
    pages = max(page.pages_paid, JSONSEO_MIN_PAGES)
    cost = pages * JSONSEO_PRICE_SERP_PAGE
    if page.request.ai and page.ai_answer is not None:
        cost += JSONSEO_PRICE_AI_ANSWER
    if page.request.ads:
        cost += page.pages_with_ads * JSONSEO_PRICE_ADS_PAGE
    return cost


def format_rub(amount: Decimal) -> str:
    """Сумма для показа: ``1 234,50 ₽``, ``0,034 ₽``.

    Минимум 2 знака после запятой, максимум 3 (реклама стоит 0,002 ₽).
    """
    quantized = amount.quantize(Decimal("0.001"))
    text = f"{quantized:,.3f}"
    if text.endswith("0"):
        text = text[:-1]
    return text.replace(",", " ").replace(".", ",") + " ₽"
