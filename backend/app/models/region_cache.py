"""Кэш поиска регионов Яндекса и Google (бесплатный метод с лимитом 30 запросов в минуту)."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.constants import REGION_QUERY_MAX_LENGTH
from app.db.base import Base
from app.db.types import UTCDateTime

ENGINE_MAX_LENGTH = 16
LANG_MAX_LENGTH = 8


class RegionCache(Base):
    """Результат поиска регионов по строке (ПС + язык + нормализованная строка).

    ``regions`` — список регионов в формате API программы (``RegionOut``).
    """

    __tablename__ = "region_cache"
    __table_args__ = (UniqueConstraint("engine", "lang", "query"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    engine: Mapped[str] = mapped_column(String(ENGINE_MAX_LENGTH))
    lang: Mapped[str] = mapped_column(String(LANG_MAX_LENGTH))
    query: Mapped[str] = mapped_column(String(REGION_QUERY_MAX_LENGTH))
    regions: Mapped[list[dict[str, Any]]] = mapped_column(JSON)
    fetched_at: Mapped[datetime] = mapped_column(UTCDateTime())
