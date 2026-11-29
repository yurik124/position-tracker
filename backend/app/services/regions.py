"""Поиск регионов Яндекса и Google с кэшем в БД."""

import logging
import re
from datetime import datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.schemas import GoogleRegion, YandexRegion
from app.clients.search_engine import SearchEngine
from app.core.constants import REGION_CACHE_TTL_DAYS, REGION_QUERY_MIN_LENGTH
from app.core.exceptions import AppError
from app.db.types import utc_now
from app.repositories import region_cache as region_cache_repository
from app.schemas.jsonseo import RegionLang, RegionOut, RegionSearchResponse

logger = logging.getLogger(__name__)

_SPACES = re.compile(r"\s+")


def normalize_region_query(name: str) -> str:
    """Строка поиска для кэша: нижний регистр, ё → е, одиночные пробелы.

    Raises:
        AppError: Строка короче минимума (код 422).
    """
    query = _SPACES.sub(" ", name.strip().lower().replace("ё", "е"))
    if len(query) < REGION_QUERY_MIN_LENGTH:
        msg = f"Введите не меньше {REGION_QUERY_MIN_LENGTH} символов названия региона"
        raise AppError(msg, status_code=422)
    return query


def _from_yandex(region: YandexRegion) -> RegionOut:
    """Регион Яндекса в формат API программы."""
    return RegionOut(id=region.id, name=region.name, description=region.subname)


def _from_google(region: GoogleRegion) -> RegionOut:
    """Регион Google в формат API программы."""
    return RegionOut(
        id=region.id,
        name=region.name,
        description=region.canonical_name or region.subname,
        type_name=region.type_name,
        uule=region.uule,
    )


async def _fetch(
    client: JsonSeoClient, engine: SearchEngine, query: str, lang: RegionLang
) -> list[RegionOut]:
    """Запрашивает регионы у jsonseo."""
    if engine is SearchEngine.YANDEX:
        yandex = await client.yandex_regions(query, lang)
        return [_from_yandex(region) for region in yandex.regions]
    google = await client.google_regions(query, lang)
    return [_from_google(region) for region in google.regions]


async def search_regions(
    session: AsyncSession,
    client: JsonSeoClient,
    engine: SearchEngine,
    name: str,
    lang: RegionLang = "ru",
    *,
    now: datetime | None = None,
    ttl: timedelta = timedelta(days=REGION_CACHE_TTL_DAYS),
) -> RegionSearchResponse:
    """Ищет регионы: сначала в кэше, при промахе или устаревании — в jsonseo.

    Args:
        session: Сессия БД.
        client: Клиент jsonseo.
        engine: Поисковая система.
        name: Название (часть названия) или ID региона.
        lang: Язык названий.
        now: Текущее время (для тестов).
        ttl: Срок жизни записи кэша.

    Returns:
        Регионы и признак «из кэша».

    Raises:
        AppError: Слишком короткая строка.
        JsonSeoError: Ошибка API (при промахе кэша).
    """
    query = normalize_region_query(name)
    now = now or utc_now()
    entry = await region_cache_repository.get(session, engine.value, lang, query)
    if entry is not None and now - entry.fetched_at < ttl:
        regions = [RegionOut.model_validate(item) for item in entry.regions]
        return RegionSearchResponse(
            engine=engine, query=query, regions=regions, cached=True, fetched_at=entry.fetched_at
        )
    regions = await _fetch(client, engine, query, lang)
    await region_cache_repository.save(
        session, engine.value, lang, query, [r.model_dump(mode="json") for r in regions], now
    )
    logger.info("Регионы %s по «%s»: найдено %s", engine.value, query, len(regions))
    return RegionSearchResponse(
        engine=engine, query=query, regions=regions, cached=False, fetched_at=now
    )
