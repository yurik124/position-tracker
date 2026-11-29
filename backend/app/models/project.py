"""Проект — сайт, позиции которого отслеживаются."""

from sqlalchemy import JSON, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

PROJECT_NAME_MAX_LENGTH = 200
# Максимальная длина доменного имени (RFC 1035).
DOMAIN_MAX_LENGTH = 253


class Project(TimestampMixin, Base):
    """Проект: сайт с доменом, зеркалами и поддоменами.

    Сайт в выдаче ищется по домену и зеркалам; с ``include_subdomains``
    засчитываются и поддомены (``www`` засчитывается всегда).
    """

    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(PROJECT_NAME_MAX_LENGTH), unique=True)
    domain: Mapped[str] = mapped_column(String(DOMAIN_MAX_LENGTH))
    mirrors: Mapped[list[str]] = mapped_column(JSON, default=list)
    include_subdomains: Mapped[bool] = mapped_column(Boolean, default=False)
