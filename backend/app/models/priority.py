"""Приоритет запроса: от него зависит частота проверки (расписания — этап 5)."""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

PRIORITY_NAME_MAX_LENGTH = 100


class Priority(TimestampMixin, Base):
    """Уровень приоритета (общий для всех проектов).

    Названия и число уровней настраиваются; ``position`` — порядок
    в списке (0 — самый высокий).
    """

    __tablename__ = "priorities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(PRIORITY_NAME_MAX_LENGTH), unique=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
