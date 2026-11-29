"""Типы столбцов и помощники для дат.

Все даты в БД хранятся в UTC. SQLite не хранит часовой пояс, поэтому
``UTCDateTime`` приводит дату к UTC при записи и добавляет пояс UTC при чтении.
"""

from datetime import UTC, datetime

from sqlalchemy import DateTime, Dialect
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    """Текущее время в UTC (с часовым поясом)."""
    return datetime.now(UTC)


class UTCDateTime(TypeDecorator[datetime]):
    """Дата и время в UTC.

    Принимает только даты с часовым поясом (иначе ``ValueError``),
    всегда возвращает дату с поясом UTC.
    """

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:  # noqa: ARG002
        """Приводит дату к UTC перед записью в БД.

        Raises:
            ValueError: Дата без часового пояса.
        """
        if value is None:
            return None
        if value.tzinfo is None:
            msg = "Дата без часового пояса: в БД сохраняются только даты в UTC"
            raise ValueError(msg)
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:  # noqa: ARG002
        """Добавляет пояс UTC к дате, прочитанной из БД."""
        if value is None:
            return None
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
