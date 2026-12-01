"""Разовая быстрая проверка одного запроса (раздел 7.3 инструкции).

Хранится отдельно от рядов позиций: запроса может не быть в отслеживании,
а параметры (ПС, устройство, регион, глубина) задаются вручную, не профилем.
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import JSON, Boolean, ForeignKey, Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.clients.search_engine import Device, SearchEngine
from app.db.base import Base
from app.db.types import MoneyType, StrEnumType, UTCDateTime
from app.models.check_profile import REGION_NAME_MAX_LENGTH
from app.models.query import QUERY_TEXT_MAX_LENGTH, URL_MAX_LENGTH


class QuickCheck(Base):
    """Результат быстрой проверки: параметры, стоимость, позиции и снимок выдачи."""

    __tablename__ = "quick_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime())
    text: Mapped[str] = mapped_column(String(QUERY_TEXT_MAX_LENGTH))
    engine: Mapped[SearchEngine] = mapped_column(StrEnumType(SearchEngine))
    device: Mapped[Device] = mapped_column(StrEnumType(Device))
    region_id: Mapped[int] = mapped_column(Integer)
    region_name: Mapped[str] = mapped_column(String(REGION_NAME_MAX_LENGTH))
    depth_pages: Mapped[int] = mapped_column(Integer)
    ai: Mapped[bool] = mapped_column(Boolean)
    ads: Mapped[bool] = mapped_column(Boolean)
    cost: Mapped[Decimal] = mapped_column(MoneyType())
    organic_position: Mapped[int | None] = mapped_column(Integer)
    actual_position: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(String(URL_MAX_LENGTH))
    site_urls: Mapped[list[str]] = mapped_column(JSON, default=list)
    pages_paid: Mapped[int] = mapped_column(Integer)
    exhausted: Mapped[bool] = mapped_column(Boolean)
    has_ai_answer: Mapped[bool] = mapped_column(Boolean)
    cited_in_ai: Mapped[bool] = mapped_column(Boolean)
    ads_count: Mapped[int] = mapped_column(Integer)
    site_in_ads: Mapped[bool] = mapped_column(Boolean)
    format_version: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[bytes] = mapped_column(LargeBinary)
