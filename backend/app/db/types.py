"""Типы столбцов и помощники для дат.

Все даты в БД хранятся в UTC. SQLite не хранит часовой пояс, поэтому
``UTCDateTime`` приводит дату к UTC при записи и добавляет пояс UTC при чтении.
"""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import DateTime, Dialect, String
from sqlalchemy.types import TypeDecorator

# Длина строкового столбца для значений перечислений.
ENUM_MAX_LENGTH = 32
# Длина строки для денег: «12345678.123».
MONEY_MAX_LENGTH = 32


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


class StrEnumType[E: StrEnum](TypeDecorator[E]):
    """Перечисление ``StrEnum``, хранимое строкой (значением, а не именем).

    В БД — обычный ``VARCHAR``: новые значения перечисления не требуют миграции.
    При чтении неизвестного значения — ``ValueError``.
    """

    impl = String
    cache_ok = True

    def __init__(self, enum_class: type[E], length: int = ENUM_MAX_LENGTH) -> None:
        """Создаёт тип столбца.

        Args:
            enum_class: Класс перечисления.
            length: Длина строки в БД.
        """
        super().__init__(length)
        self.enum_class = enum_class

    def process_bind_param(self, value: E | None, dialect: Dialect) -> str | None:  # noqa: ARG002
        """Записывает значение перечисления (проверяя, что оно допустимо)."""
        return None if value is None else self.enum_class(value).value

    def process_result_value(self, value: str | None, dialect: Dialect) -> E | None:  # noqa: ARG002
        """Превращает строку из БД в элемент перечисления."""
        return None if value is None else self.enum_class(value)


class MoneyType(TypeDecorator[Decimal]):
    """Деньги (``Decimal``), хранимые строкой.

    SQLite не умеет точные десятичные числа: ``NUMERIC`` превращается в float
    и теряет копейки. Строка ``"0.034"`` хранит сумму без потерь.
    """

    impl = String
    cache_ok = True

    def __init__(self) -> None:
        """Создаёт тип столбца."""
        super().__init__(MONEY_MAX_LENGTH)

    def process_bind_param(self, value: Decimal | None, dialect: Dialect) -> str | None:  # noqa: ARG002
        """Записывает сумму строкой."""
        return None if value is None else str(Decimal(value))

    def process_result_value(self, value: str | None, dialect: Dialect) -> Decimal | None:  # noqa: ARG002
        """Читает сумму как ``Decimal``."""
        return None if value is None else Decimal(value)
