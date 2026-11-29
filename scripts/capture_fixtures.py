"""Съёмка реальных ответов jsonseo для тестов (запускает пользователь, запросы платные).

Запуск из корня репозитория::

    uv run python scripts/capture_fixtures.py

Что делает:

1. Берёт ключ API из Диспетчера учётных данных (или ``PT_JSONSEO_API_KEY``),
   если ключа нет — спрашивает его (ввод скрыт) и предлагает сохранить.
2. Показывает баланс и оценку стоимости, ждёт подтверждения.
3. Выполняет запросы на нейтральной фразе и сохраняет ответы в
   ``backend/tests/fixtures/jsonseo/real/`` (ключ в файлы не попадает).
4. Печатает фактическую стоимость и проверку «ai=1 вместе с pages>1».
"""

import asyncio
import getpass
import json
import sys
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from pydantic import SecretStr

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.engines import GoogleClient, YandexClient
from app.clients.jsonseo.http import JsonSeoTransport, ParamValue
from app.clients.jsonseo.schemas import GraphType, WordstatKind
from app.clients.search_engine import Device, SearchEngineClient, SearchRequest, SerpPage
from app.core.config import get_settings
from app.core.constants import JSONSEO_TIMEOUT_SECONDS, SECRET_JSONSEO_API_KEY
from app.core.exceptions import AppError, JsonSeoError
from app.core.secrets import SecretStore, create_secret_store
from app.services.checks.cost import SerpBatch, actual_serp_cost, estimate_check, format_rub

ROOT_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT_DIR / "backend" / "tests" / "fixtures" / "jsonseo" / "real"

# Нейтральные запросы: в публичный репозиторий не попадают данные сайта пользователя.
QUERY = "купить ноутбук"
BAD_SYNTAX_QUERY = "купить [ноутбук"
YANDEX_MOSCOW = 213
GOOGLE_MOSCOW = 1011969
BREAK_DOMAIN = "dns-shop.ru"
KEY_MASK = "***"

Action = Callable[[], Awaitable[object]]


class RecordingTransport:
    """Транспорт, который сохраняет каждый ответ в файл ``<имя>.json``.

    Args:
        inner: Настоящий транспорт.
        api_key: Ключ — вычищается из сохранённых ответов на всякий случай.
    """

    def __init__(self, inner: JsonSeoTransport, api_key: str) -> None:
        """Создаёт записывающий транспорт."""
        self._inner = inner
        self._api_key = api_key
        self.name: str | None = None  # None — ответ не сохранять

    async def request(
        self,
        path: str,
        params: Mapping[str, ParamValue],
        *,
        read_timeout: float = JSONSEO_TIMEOUT_SECONDS,
    ) -> dict[str, Any]:
        """Выполняет запрос и сохраняет ответ."""
        body = await self._inner.request(path, params, read_timeout=read_timeout)
        if self.name is not None:
            self.save(self.name, {"request": {"path": path, **params}, "response": body})
        return body

    def save(self, name: str, data: dict[str, Any]) -> None:
        """Сохраняет данные в JSON (UTF-8, с отступами), вычищая ключ."""
        text = json.dumps(data, ensure_ascii=False, indent=2, default=str)
        text = text.replace(self._api_key, KEY_MASK)
        (OUTPUT_DIR / f"{name}.json").write_text(text + "\n", encoding="utf-8")


@dataclass
class Report:
    """Итоги съёмки: стоимость выдачи и ошибки."""

    serp_cost: Decimal = Decimal(0)
    other_requests: int = 0
    errors: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


def obtain_api_key(store: SecretStore) -> SecretStr:
    """Ключ из хранилища; если его нет — спрашивает и предлагает сохранить."""
    found = store.lookup(SECRET_JSONSEO_API_KEY)
    if found is not None:
        print(f"Ключ API найден ({found[1].value}).")
        return found[0]
    value = getpass.getpass("Ключ API jsonseo (ввод скрыт): ").strip()
    if not value:
        sys.exit("Ключ не введён.")
    if input("Сохранить ключ в Диспетчер учётных данных Windows? [д/н]: ").lower() in {"д", "y"}:
        store.save(SECRET_JSONSEO_API_KEY, value)
        print("Ключ сохранён.")
    return SecretStr(value)


def estimate() -> tuple[Decimal, Decimal]:
    """Оценка стоимости всех платных запросов скрипта: (от, до)."""
    result = estimate_check(
        [
            SerpBatch(queries=1, pages=2, ai=True, ads=True),  # Яндекс ПК
            SerpBatch(queries=1, pages=1),  # Яндекс мобильные
            SerpBatch(queries=1, pages=3),  # Яндекс break_domain
            SerpBatch(queries=1, pages=1, ai=True),  # запасной: ai=1 на 1 странице
            SerpBatch(queries=1, pages=2, ai=True, ads=True),  # Google ПК
            SerpBatch(queries=1, pages=1),  # Google мобильные
        ],
        frequency_requests=3,  # base, phrase, ошибка синтаксиса
        seasonality_requests=1,
        other_requests=3,  # подсказки ×2, списки Вордстата
    )
    return result.total.low, result.total.high


async def run_step(
    recorder: RecordingTransport, report: Report, name: str, action: Action
) -> object | None:
    """Выполняет один запрос, ошибку сохраняет в ``<имя>.error.json``."""
    recorder.name = name
    try:
        result = await action()
    except (JsonSeoError, ValueError) as exc:
        status = getattr(exc, "upstream_status", None)
        message = getattr(exc, "message", str(exc))
        report.errors[name] = f"{status}: {message}"
        recorder.save(f"{name}.error", {"status": status, "message": message})
        print(f"  {name}: ошибка {status} — {message}")
        return None
    print(f"  {name}: ок")
    if isinstance(result, SerpPage):
        report.serp_cost += actual_serp_cost(result)
    return result


async def capture_serp(
    recorder: RecordingTransport,
    report: Report,
    yandex: SearchEngineClient,
    google: SearchEngineClient,
) -> None:
    """Выдача Яндекса и Google, включая проверку ai=1 вместе с pages=2."""
    desktop_ai = SearchRequest(
        text=QUERY, region=YANDEX_MOSCOW, device=Device.DESKTOP, pages=2, ai=True, ads=True
    )
    page = await run_step(
        recorder, report, "yandex_desktop_p2_ai_ads", lambda: yandex.search(desktop_ai)
    )
    error = report.errors.get("yandex_desktop_p2_ai_ads", "")
    if isinstance(page, SerpPage):
        answer = "пришёл" if page.ai_answer else "не пришёл"
        report.notes.append(f"ai=1 с pages=2 принят (ИИ-ответ {answer}).")
    elif error.startswith("422"):
        report.notes.append("ai=1 с pages=2 отклонён (422) — нужен отдельный запрос 1-й страницы.")
        single = SearchRequest(text=QUERY, region=YANDEX_MOSCOW, device=Device.DESKTOP, ai=True)
        await run_step(recorder, report, "yandex_desktop_p1_ai", lambda: yandex.search(single))
    else:
        report.notes.append("ai=1 с pages=2 проверить не удалось — см. ошибку запроса.")

    mobile = SearchRequest(text=QUERY, region=YANDEX_MOSCOW, device=Device.MOBILE)
    await run_step(recorder, report, "yandex_mobile_p1", lambda: yandex.search(mobile))
    stop = SearchRequest(
        text=QUERY, region=YANDEX_MOSCOW, device=Device.DESKTOP, pages=3, break_domain=BREAK_DOMAIN
    )
    await run_step(recorder, report, "yandex_break_domain", lambda: yandex.search(stop))

    g_desktop = SearchRequest(
        text=QUERY, region=GOOGLE_MOSCOW, device=Device.DESKTOP, pages=2, ai=True, ads=True
    )
    await run_step(recorder, report, "google_desktop_p2_ai_ads", lambda: google.search(g_desktop))
    g_mobile = SearchRequest(text=QUERY, region=GOOGLE_MOSCOW, device=Device.MOBILE)
    await run_step(recorder, report, "google_mobile_p1", lambda: google.search(g_mobile))


async def capture_other(
    recorder: RecordingTransport, report: Report, client: JsonSeoClient
) -> None:
    """Регионы, подсказки, Вордстат и ошибка 422 (неверная глубина, бесплатно)."""
    free: list[tuple[str, Action]] = [
        ("yandex_regions", lambda: client.yandex_regions("Москва")),
        ("google_regions", lambda: client.google_regions("Москва")),
        ("error_422_pages", lambda: recorder.request("/yandex", {"text": QUERY, "pages": 21})),
    ]
    paid: list[tuple[str, Action]] = [
        ("yandex_suggest", lambda: client.yandex_suggest(QUERY, region=YANDEX_MOSCOW)),
        ("google_suggest", lambda: client.google_suggest(QUERY, region=GOOGLE_MOSCOW, hl="ru")),
        ("wordstat", lambda: client.wordstat(QUERY, regions=[YANDEX_MOSCOW])),
        ("frequency_base", lambda: client.frequency(QUERY, regions=[YANDEX_MOSCOW])),
        (
            "frequency_phrase",
            lambda: client.frequency(f'"{QUERY}"', WordstatKind.PHRASE, [YANDEX_MOSCOW]),
        ),
        ("frequency_syntax_error", lambda: client.frequency(BAD_SYNTAX_QUERY)),
        (
            "graph_month",
            lambda: client.graph(QUERY, regions=[YANDEX_MOSCOW], graph_type=GraphType.MONTH),
        ),
    ]
    for name, action in free:
        await run_step(recorder, report, name, action)
    for name, action in paid:
        await run_step(recorder, report, name, action)
        report.other_requests += 1


def confirm(balance: Decimal) -> bool:
    """Показывает оценку и баланс, спрашивает подтверждение."""
    low, high = estimate()
    print(f"\nОценка стоимости: от {format_rub(low)} до {format_rub(high)}")
    print(f"Баланс jsonseo: {format_rub(balance)}")
    if high > balance:
        print("Баланса не хватает на худший случай — пополните баланс.")
        return False
    return input("Выполнить запросы? [д/н]: ").strip().lower() in {"д", "да", "y", "yes"}


def print_report(report: Report, balance_before: Decimal, balance_after: Decimal | None) -> None:
    """Итоги: стоимость, баланс, проверки, ошибки."""
    other = report.other_requests * Decimal("0.01")
    print(f"\nФактическая стоимость (по ответам): {format_rub(report.serp_cost + other)}")
    if balance_after is not None:
        print(f"Списано по балансу: {format_rub(balance_before - balance_after)}")
    for note in report.notes:
        print(f"• {note}")
    if report.errors:
        print("Ошибки:", *(f"  {name} — {text}" for name, text in report.errors.items()), sep="\n")
    print(f"\nОтветы сохранены в {OUTPUT_DIR.relative_to(ROOT_DIR)}")
    print("Пришлите вывод скрипта; файлы закоммитьте: git add backend/tests/fixtures")


async def main() -> None:
    """Точка входа скрипта."""
    store = create_secret_store(get_settings())
    api_key = obtain_api_key(store)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    async with JsonSeoTransport(lambda: api_key) as transport:
        recorder = RecordingTransport(transport, api_key.get_secret_value())
        client = JsonSeoClient(recorder)
        recorder.name = None  # баланс пользователя в публичный репозиторий не сохраняем
        balance_before = (await client.balance()).balance
        if not confirm(balance_before):
            sys.exit("Отменено.")
        report = Report()
        print("\nЗапросы:")
        await capture_serp(recorder, report, YandexClient(client), GoogleClient(client))
        await capture_other(recorder, report, client)
        recorder.name = None
        balance_after = (await client.balance()).balance
    recorder.save(
        "_summary",
        {
            "captured_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "notes": report.notes,
            "errors": report.errors,
            "spent": str(balance_before - balance_after),
        },
    )
    print_report(report, balance_before, balance_after)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except AppError as exc:
        sys.exit(f"Ошибка: {exc.message}")
