"""Доступ к кэшу поиска регионов."""

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.region_cache import RegionCache


async def get(session: AsyncSession, engine: str, lang: str, query: str) -> RegionCache | None:
    """Возвращает запись кэша или ``None``.

    Args:
        session: Сессия БД.
        engine: Поисковая система (``yandex`` / ``google``).
        lang: Язык названий.
        query: Нормализованная строка поиска.
    """
    statement = select(RegionCache).where(
        RegionCache.engine == engine, RegionCache.lang == lang, RegionCache.query == query
    )
    return (await session.execute(statement)).scalar_one_or_none()


async def save(
    session: AsyncSession,
    engine: str,
    lang: str,
    query: str,
    regions: list[dict[str, Any]],
    fetched_at: datetime,
) -> RegionCache:
    """Создаёт или обновляет запись кэша и фиксирует транзакцию.

    Returns:
        Сохранённая запись.
    """
    entry = await get(session, engine, lang, query)
    if entry is None:
        entry = RegionCache(engine=engine, lang=lang, query=query)
        session.add(entry)
    entry.regions = regions
    entry.fetched_at = fetched_at
    await session.commit()
    return entry
