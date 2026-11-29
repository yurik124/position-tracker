"""Значения модулей-переключателей на разных уровнях (раздел 6 инструкции)."""

from sqlalchemy import Boolean, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.features import FeatureScope
from app.db.base import Base, TimestampMixin
from app.db.types import StrEnumType

FEATURE_NAME_MAX_LENGTH = 50
# scope_id для глобального уровня: у него нет своего объекта.
GLOBAL_SCOPE_ID = 0


class FeatureSetting(TimestampMixin, Base):
    """Явное значение модуля на уровне: «вкл.» или «выкл.».

    ``feature`` — значение ``app.core.features.Feature``; хранится строкой,
    чтобы неизвестный (удалённый) модуль не ломал чтение.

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
