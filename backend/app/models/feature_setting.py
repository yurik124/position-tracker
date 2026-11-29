"""Значения модулей-переключателей на разных уровнях (раздел 6 инструкции)."""

from enum import StrEnum

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import StrEnumType

FEATURE_NAME_MAX_LENGTH = 50
# scope_id для глобального уровня: у него нет своего объекта.
GLOBAL_SCOPE_ID = 0


class FeatureScope(StrEnum):
    """Уровень, на котором задано значение модуля."""

    GLOBAL = "global"
    PROJECT = "project"
    PROFILE = "profile"
    QUERY_GROUP = "query_group"  # только для частотности (этап 6)


class FeatureSetting(TimestampMixin, Base):
    """Явное значение модуля на уровне: «вкл.» или «выкл.».

    Нет записи — «как у родителя». ``scope_id`` — ID проекта, профиля или группы;
    для глобального уровня — ``GLOBAL_SCOPE_ID``. Записи удаляет сервис
    вместе с объектом (внешнего ключа нет: уровни разные).
    """

    __tablename__ = "feature_settings"
    __table_args__ = (UniqueConstraint("scope", "scope_id", "feature"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    scope: Mapped[FeatureScope] = mapped_column(StrEnumType(FeatureScope))
    scope_id: Mapped[int] = mapped_column(Integer, default=GLOBAL_SCOPE_ID)
    feature: Mapped[str] = mapped_column(String(FEATURE_NAME_MAX_LENGTH))
    enabled: Mapped[bool] = mapped_column(Boolean)
