"""Модель глобальных настроек приложения (ключ — значение)."""

from typing import Any

from sqlalchemy import JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin

SETTING_KEY_MAX_LENGTH = 100


class AppSetting(TimestampMixin, Base):
    """Глобальная настройка программы.

    Значение хранится в JSON: число, строка, список или объект.
    Секреты сюда не записываются — они в keyring.
    """

    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(SETTING_KEY_MAX_LENGTH), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON, nullable=True)
