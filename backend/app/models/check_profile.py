"""Профиль проверки: поисковая система, устройство, регион и глубина."""

from sqlalchemy import Boolean, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.clients.search_engine import Device, SearchEngine
from app.db.base import Base, TimestampMixin
from app.db.types import StrEnumType
from app.models.project import Project

PROFILE_NAME_MAX_LENGTH = 200
REGION_NAME_MAX_LENGTH = 200


class CheckProfile(TimestampMixin, Base):
    """Настройки, с которыми проверяются позиции запросов проекта.

    Один запрос можно проверять в нескольких профилях — например, по региону
    и по стране, на ПК и на мобильных. В проекте не бывает двух профилей
    с одинаковыми ПС, устройством и регионом.

    ``region_id`` — код региона для API (``lr`` Яндекса или ID региона Google),
    ``region_name`` — название для интерфейса.
    ``break_domain`` — «экономный режим»: дешевле, но скрывает выдачу ниже сайта.
    """

    __tablename__ = "check_profiles"
    __table_args__ = (UniqueConstraint("project_id", "engine", "device", "region_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(PROFILE_NAME_MAX_LENGTH))
    engine: Mapped[SearchEngine] = mapped_column(StrEnumType(SearchEngine))
    device: Mapped[Device] = mapped_column(StrEnumType(Device))
    region_id: Mapped[int] = mapped_column(Integer)
    region_name: Mapped[str] = mapped_column(String(REGION_NAME_MAX_LENGTH))
    depth_pages: Mapped[int] = mapped_column(Integer)
    break_domain: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    project: Mapped[Project] = relationship(lazy="raise")
