"""Запуски проверок, задачи, результаты позиций и снимки выдачи."""

from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin
from app.db.types import MoneyType, StrEnumType, UTCDateTime
from app.models.query import URL_MAX_LENGTH

ERROR_MAX_LENGTH = 1000


class CheckRunType(StrEnum):
    """Вид запуска."""

    MANUAL = "manual"  # ручной (кнопка «Проверить»)
    SCHEDULED = "scheduled"  # по расписанию (этап 5)
    CATCHUP = "catchup"  # догоняющий после пропуска (этап 5)
    QUICK = "quick"  # разовая быстрая проверка одного запроса


class CheckRunStatus(StrEnum):
    """Состояние запуска."""

    QUEUED = "queued"  # создан, ещё не начался
    RUNNING = "running"
    DONE = "done"  # все задачи выполнены (часть могла завершиться ошибкой)
    STOPPED = "stopped"  # остановлен пользователем или кончились деньги
    INTERRUPTED = "interrupted"  # программа закрылась во время проверки
    FAILED = "failed"  # сбой движка


class CheckTaskStatus(StrEnum):
    """Состояние задачи «запрос × профиль»."""

    PENDING = "pending"  # не выполнена (оплаты не было)
    DONE = "done"  # выдача получена и оплачена
    FAILED = "failed"  # ошибка после всех повторов


class CheckRun(TimestampMixin, Base):
    """Запуск проверки позиций.

    Оценка — диапазон «от — до» на момент запуска; ``actual_cost`` — сумма
    стоимостей выполненных задач.
    """

    __tablename__ = "check_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True
    )
    run_type: Mapped[CheckRunType] = mapped_column(StrEnumType(CheckRunType))
    status: Mapped[CheckRunStatus] = mapped_column(
        StrEnumType(CheckRunStatus), default=CheckRunStatus.QUEUED
    )
    started_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    estimate_low: Mapped[Decimal] = mapped_column(MoneyType())
    estimate_high: Mapped[Decimal] = mapped_column(MoneyType())
    actual_cost: Mapped[Decimal] = mapped_column(MoneyType(), default=Decimal(0))
    tasks_total: Mapped[int] = mapped_column(Integer, default=0)
    tasks_done: Mapped[int] = mapped_column(Integer, default=0)
    tasks_failed: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(String(ERROR_MAX_LENGTH))


class CheckTask(Base):
    """Задача запуска: один запрос в одном профиле.

    Настройки (глубина, ИИ-ответ, реклама) фиксируются при создании запуска:
    продолжение после сбоя проверяет то же, что было оценено.
    Выполненная задача повторно не отправляется — оплаченный запрос не оплачивается дважды.
    """

    __tablename__ = "check_tasks"
    __table_args__ = (UniqueConstraint("run_id", "query_id", "profile_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("check_runs.id", ondelete="CASCADE"))
    query_id: Mapped[int] = mapped_column(ForeignKey("queries.id", ondelete="CASCADE"), index=True)
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("check_profiles.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[CheckTaskStatus] = mapped_column(
        StrEnumType(CheckTaskStatus), default=CheckTaskStatus.PENDING
    )
    depth_pages: Mapped[int] = mapped_column(Integer)
    ai: Mapped[bool] = mapped_column(Boolean)
    ads: Mapped[bool] = mapped_column(Boolean)
    cost: Mapped[Decimal | None] = mapped_column(MoneyType())
    error: Mapped[str | None] = mapped_column(String(ERROR_MAX_LENGTH))
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime())


class PositionResult(Base):
    """Позиция сайта по запросу в профиле на момент проверки.

    ``organic_position`` — среди органики, ``actual_position`` — среди всех
    карточек (с рекламой и колдунщиками); ``None`` — сайт не найден в глубине.
    ``site_urls`` — все URL сайта в выдаче по порядку (для каннибализации).
    """

    __tablename__ = "position_results"
    __table_args__ = (
        Index("ix_position_results_query_profile_checked", "query_id", "profile_id", "checked_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("check_runs.id", ondelete="CASCADE"), index=True)
    task_id: Mapped[int] = mapped_column(
        ForeignKey("check_tasks.id", ondelete="CASCADE"), unique=True
    )
    query_id: Mapped[int] = mapped_column(ForeignKey("queries.id", ondelete="CASCADE"))
    profile_id: Mapped[int] = mapped_column(
        ForeignKey("check_profiles.id", ondelete="CASCADE"), index=True
    )
    checked_at: Mapped[datetime] = mapped_column(UTCDateTime())
    organic_position: Mapped[int | None] = mapped_column(Integer)
    actual_position: Mapped[int | None] = mapped_column(Integer)
    url: Mapped[str | None] = mapped_column(String(URL_MAX_LENGTH))
    site_urls: Mapped[list[str]] = mapped_column(JSON, default=list)
    depth_pages: Mapped[int] = mapped_column(Integer)
    pages_paid: Mapped[int] = mapped_column(Integer)
    exhausted: Mapped[bool] = mapped_column(Boolean)
    has_ai_answer: Mapped[bool] = mapped_column(Boolean)
    cited_in_ai: Mapped[bool] = mapped_column(Boolean)
    ads_count: Mapped[int] = mapped_column(Integer)
    site_in_ads: Mapped[bool] = mapped_column(Boolean)


class SerpSnapshot(Base):
    """Снимок выдачи для результата: карточки, ИИ-ответ, реклама (JSON, сжатый zlib).

    ``format_version`` — версия формата ``data``, чтобы старые снимки читались
    после изменений.
    """

    __tablename__ = "serp_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    result_id: Mapped[int] = mapped_column(
        ForeignKey("position_results.id", ondelete="CASCADE"), unique=True
    )
    format_version: Mapped[int] = mapped_column(Integer)
    data: Mapped[bytes] = mapped_column(LargeBinary)
