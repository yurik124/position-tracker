"""Маршруты jsonseo: баланс и поиск регионов (оба бесплатные)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import JsonSeoClientDep, SessionDep
from app.clients.search_engine import SearchEngine
from app.core.constants import REGION_QUERY_MAX_LENGTH, REGION_QUERY_MIN_LENGTH
from app.schemas.jsonseo import BalanceOut, RegionLang, RegionSearchResponse
from app.services import account as account_service
from app.services import regions as regions_service

router = APIRouter(prefix="/jsonseo", tags=["jsonseo"])


@router.get("/balance", summary="Баланс jsonseo")
async def balance(client: JsonSeoClientDep) -> BalanceOut:
    """Возвращает баланс jsonseo (бесплатно)."""
    return await account_service.get_balance(client)


@router.get("/regions", summary="Поиск региона Яндекса или Google")
async def regions(
    session: SessionDep,
    client: JsonSeoClientDep,
    engine: Annotated[SearchEngine, Query(description="Поисковая система")],
    name: Annotated[
        str,
        Query(
            min_length=REGION_QUERY_MIN_LENGTH,
            max_length=REGION_QUERY_MAX_LENGTH,
            description="Название или ID региона",
        ),
    ],
    lang: Annotated[RegionLang, Query(description="Язык названий")] = "ru",
) -> RegionSearchResponse:
    """Ищет регионы по названию; повторный поиск берётся из кэша."""
    return await regions_service.search_regions(session, client, engine, name, lang)
