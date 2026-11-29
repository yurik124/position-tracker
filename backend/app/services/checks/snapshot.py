"""Снимок выдачи: общая модель ``SerpPage`` ↔ сжатый JSON для таблицы ``serp_snapshots``.

Хранится общая модель (а не ответ jsonseo), чтобы просмотр и сравнение выдачи
не зависели от поставщика API.
"""

import dataclasses
import json
import zlib
from typing import Any

from app.clients.search_engine import SerpPage

# Версия формата: меняется, если меняется состав полей.
SNAPSHOT_FORMAT_VERSION = 1


def snapshot_dict(page: SerpPage) -> dict[str, Any]:
    """Выдача в виде словаря: карточки, ИИ-ответ, реклама и параметры запроса."""
    return {
        "engine": page.engine.value,
        "request": dataclasses.asdict(page.request),
        "pages_paid": page.pages_paid,
        "exhausted": page.exhausted,
        "break_domain_hit": page.break_domain_hit,
        "cards": [dataclasses.asdict(card) for card in page.cards],
        "ai_answer": dataclasses.asdict(page.ai_answer) if page.ai_answer else None,
        "ads": [dataclasses.asdict(ad) for ad in page.ads],
    }


def dump_snapshot(page: SerpPage) -> bytes:
    """Сжатый JSON выдачи (UTF-8, zlib)."""
    text = json.dumps(snapshot_dict(page), ensure_ascii=False, separators=(",", ":"))
    return zlib.compress(text.encode("utf-8"))


def load_snapshot(data: bytes) -> dict[str, Any]:
    """Читает снимок, сохранённый ``dump_snapshot``."""
    result: dict[str, Any] = json.loads(zlib.decompress(data).decode("utf-8"))
    return result
