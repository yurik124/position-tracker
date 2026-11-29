"""Тесты оценки и фактической стоимости."""

from decimal import Decimal

import pytest

from app.clients.search_engine import (
    AdData,
    AiAnswerData,
    Device,
    SearchEngine,
    SearchRequest,
    SerpPage,
)
from app.services.checks.cost import (
    CostRange,
    SerpBatch,
    actual_serp_cost,
    estimate_check,
    format_rub,
)


def d(value: str) -> Decimal:
    return Decimal(value)


def test_positions_only() -> None:
    estimate = estimate_check([SerpBatch(queries=100, pages=3)])

    assert estimate.positions == CostRange(d("1.00"), d("3.00"))
    assert estimate.ai_answers.is_zero
    assert estimate.ads.is_zero
    assert estimate.total == CostRange(d("1.00"), d("3.00"))


def test_all_modules_and_profiles() -> None:
    batches = [
        SerpBatch(queries=100, pages=3, ai=True, ads=True),  # Яндекс, ПК
        SerpBatch(queries=100, pages=1, ai=False, ads=True),  # Google, мобильные
    ]

    estimate = estimate_check(
        batches, frequency_requests=200, seasonality_requests=100, other_requests=10
    )

    assert estimate.positions == CostRange(d("2.00"), d("4.00"))
    assert estimate.ai_answers == CostRange(d("0"), d("1.00"))
    assert estimate.ads == CostRange(d("0"), d("0.800"))  # 100×3×0,002 + 100×1×0,002
    assert estimate.frequency == CostRange.exact(d("2.00"))
    assert estimate.seasonality == CostRange.exact(d("1.00"))
    assert estimate.other == CostRange.exact(d("0.10"))
    assert estimate.total == CostRange(d("5.10"), d("8.90"))


def test_ads_only_first_page() -> None:
    estimate = estimate_check([SerpBatch(queries=10, pages=5, ads=True, ads_pages=1)])
    assert estimate.ads.high == d("0.020")


def test_ads_pages_capped_by_depth() -> None:
    estimate = estimate_check([SerpBatch(queries=10, pages=2, ads=True, ads_pages=5)])
    assert estimate.ads.high == d("0.040")


def test_disabled_modules_not_counted() -> None:
    estimate = estimate_check([SerpBatch(queries=50, pages=2, ai=False, ads=False)])
    assert estimate.total == estimate.positions


def test_empty_check_is_free() -> None:
    assert estimate_check([]).total.is_zero


def test_money_is_decimal() -> None:
    total = estimate_check([SerpBatch(queries=3, pages=1)]).total
    assert isinstance(total.high, Decimal)
    assert total.high == d("0.03")  # с float было бы 0.030000000000000002


@pytest.mark.parametrize(("balance", "ok"), [("3.00", True), ("2.99", False)])
def test_affordable(balance: str, ok: bool) -> None:
    estimate = estimate_check([SerpBatch(queries=100, pages=3)])
    assert estimate.affordable(d(balance)) is ok


@pytest.mark.parametrize(
    ("queries", "pages", "message"),
    [(-1, 1, "отрицательным"), (1, 0, "Глубина")],
)
def test_invalid_batch(queries: int, pages: int, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        SerpBatch(queries=queries, pages=pages)


def test_negative_requests_rejected() -> None:
    with pytest.raises(ValueError, match="отрицательным"):
        estimate_check([], frequency_requests=-1)


# --- Фактическая стоимость ---


def make_page(
    *,
    pages_paid: int,
    ai: bool = False,
    ads: bool = False,
    with_answer: bool = False,
    ad_pages: tuple[int, ...] = (),
) -> SerpPage:
    request = SearchRequest(text="q", region=213, device=Device.DESKTOP, pages=3, ai=ai, ads=ads)
    return SerpPage(
        engine=SearchEngine.YANDEX,
        request=request,
        cards=(),
        pages_paid=pages_paid,
        exhausted=False,
        ai_answer=AiAnswerData(markdown="ответ") if with_answer else None,
        ads=tuple(
            AdData(page=p, slot=None, domain=None, url=None, title=None, description=None)
            for p in ad_pages
        ),
    )


def test_actual_cost_pages_ai_ads() -> None:
    page = make_page(pages_paid=3, ai=True, ads=True, with_answer=True, ad_pages=(1, 1, 2))
    assert actual_serp_cost(page) == d("0.044")  # 0,03 + 0,01 + 2×0,002


def test_actual_cost_without_ai_answer() -> None:
    assert actual_serp_cost(make_page(pages_paid=2, ai=True)) == d("0.02")


def test_empty_serp_paid_as_one_page() -> None:
    assert actual_serp_cost(make_page(pages_paid=0)) == d("0.01")


@pytest.mark.parametrize(
    ("amount", "text"),
    [
        ("0.034", "0,034 ₽"),
        ("0.03", "0,03 ₽"),
        ("1234.5", "1 234,50 ₽"),
        ("0", "0,00 ₽"),
    ],
)
def test_format_rub(amount: str, text: str) -> None:
    assert format_rub(d(amount)) == text
