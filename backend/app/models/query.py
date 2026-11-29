"""Запросы проекта, их группы и теги."""

from enum import StrEnum

from sqlalchemy import Column, ForeignKey, Integer, String, Table, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.db.types import StrEnumType
from app.models.check_profile import CheckProfile
from app.models.priority import Priority
from app.models.project import Project

QUERY_TEXT_MAX_LENGTH = 400
GROUP_NAME_MAX_LENGTH = 200
TAG_NAME_MAX_LENGTH = 100
URL_MAX_LENGTH = 2048


class QuerySource(StrEnum):
    """Откуда запрос попал в отслеживание."""

    MANUAL = "manual"  # добавлен вручную
    IMPORT = "import"  # импорт из файла
    SUGGEST = "suggest"  # поисковые подсказки
    WORDSTAT = "wordstat"  # Вордстат
    SEARCH_CONSOLE = "search_console"  # Google Search Console
    WEBMASTER = "webmaster"  # Яндекс Вебмастер
    CONTENT_GAP = "content_gap"  # упущенные запросы


class QueryGroup(TimestampMixin, Base):
    """Группа запросов проекта (плоский список, без вложенности)."""

    __tablename__ = "query_groups"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(GROUP_NAME_MAX_LENGTH))

    project: Mapped[Project] = relationship(lazy="raise")


class Tag(TimestampMixin, Base):
    """Тег запросов проекта."""

    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(TAG_NAME_MAX_LENGTH))

    project: Mapped[Project] = relationship(lazy="raise")


# Связь «запрос ↔ тег».
query_tags = Table(
    "query_tags",
    Base.metadata,
    Column("query_id", ForeignKey("queries.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)

# Связь «запрос ↔ профиль проверки»: в каких профилях проверяется запрос.
query_profiles = Table(
    "query_profiles",
    Base.metadata,
    Column("query_id", ForeignKey("queries.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "profile_id",
        ForeignKey("check_profiles.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Query(TimestampMixin, Base):
    """Отслеживаемый поисковый запрос.

    ``normalized_text`` — текст без различий в регистре, «ё/е» и пробелах;
    по нему ищутся дубли (в проекте он уникален).
    ``created_at`` — дата добавления в отслеживание.

    Связанные объекты загружаются только явно (``selectinload``): ленивая
    загрузка в асинхронном коде запрещена (``lazy="raise"``).
    """

    __tablename__ = "queries"
    __table_args__ = (UniqueConstraint("project_id", "normalized_text"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    text: Mapped[str] = mapped_column(String(QUERY_TEXT_MAX_LENGTH))
    normalized_text: Mapped[str] = mapped_column(String(QUERY_TEXT_MAX_LENGTH))
    group_id: Mapped[int | None] = mapped_column(
        ForeignKey("query_groups.id", ondelete="SET NULL"), index=True
    )
    priority_id: Mapped[int | None] = mapped_column(
        ForeignKey("priorities.id", ondelete="SET NULL"), index=True
    )
    target_url: Mapped[str | None] = mapped_column(String(URL_MAX_LENGTH))
    source: Mapped[QuerySource] = mapped_column(
        StrEnumType(QuerySource), default=QuerySource.MANUAL
    )

    project: Mapped[Project] = relationship(lazy="raise")
    group: Mapped[QueryGroup | None] = relationship(lazy="raise")
    priority: Mapped[Priority | None] = relationship(lazy="raise")
    tags: Mapped[list[Tag]] = relationship(secondary=query_tags, lazy="raise", passive_deletes=True)
    profiles: Mapped[list[CheckProfile]] = relationship(
        secondary=query_profiles, lazy="raise", passive_deletes=True
    )
