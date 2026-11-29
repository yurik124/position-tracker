"""Схемы API проверок позиций: оценка, запуски, результаты."""

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.core.constants import QUERIES_BATCH_MAX
from app.models import CheckRunStatus, CheckRunType


class CheckTarget(BaseModel):
    """Что проверять: запросы и профили проекта."""

    query_ids: list[int] | None = Field(
        default=None,
        max_length=QUERIES_BATCH_MAX,
        description="Запросы; не задано — все запросы проекта",
    )
    profile_ids: list[int] | None = Field(
        default=None, description="Профили; не задано — все активные профили"
    )


class CostRangeOut(BaseModel):
    """Стоимость «от — до», ₽."""

    low: Decimal = Field(description="От")
    high: Decimal = Field(description="До")


class ProfileEstimateOut(BaseModel):
    """Оценка по профилю."""

    profile_id: int
    name: str = Field(description="Название профиля")
    queries: int = Field(description="Запросов в проверке")
    depth_pages: int = Field(description="Глубина, страниц")
    ai: bool = Field(description="Модуль «ИИ-ответы» включён")
    ads: bool = Field(description="Модуль «Реклама» включён")
    cost: CostRangeOut = Field(description="Стоимость по профилю")


class CheckEstimateOut(BaseModel):
    """Оценка стоимости проверки перед запуском (раздел 7.1 инструкции)."""

    tasks: int = Field(description="Пар «запрос × профиль»")
    queries: int = Field(description="Разных запросов")
    profiles: list[ProfileEstimateOut] = Field(description="По профилям")
    positions: CostRangeOut = Field(description="Позиции (страницы выдачи)")
    ai_answers: CostRangeOut = Field(description="ИИ-ответы")
    ads: CostRangeOut = Field(description="Реклама")
    total: CostRangeOut = Field(description="Итого")
    balance: Decimal | None = Field(description="Баланс jsonseo; нет — не удалось узнать")
    balance_error: str | None = Field(description="Почему баланс неизвестен")
    affordable: bool | None = Field(
        description="Хватает ли баланса на худший случай; нет — баланс неизвестен"
    )


class CheckRunOut(BaseModel):
    """Запуск проверки."""

    id: int
    project_id: int
    run_type: CheckRunType = Field(description="Вид запуска")
    status: CheckRunStatus = Field(description="Состояние")
    created_at: datetime = Field(description="Создан (UTC)")
    started_at: datetime | None = Field(description="Начат (UTC)")
    finished_at: datetime | None = Field(description="Завершён (UTC)")
    estimate_low: Decimal = Field(description="Оценка: от, ₽")
    estimate_high: Decimal = Field(description="Оценка: до, ₽")
    actual_cost: Decimal = Field(description="Фактическая стоимость, ₽")
    tasks_total: int = Field(description="Всего задач")
    tasks_done: int = Field(description="Выполнено")
    tasks_failed: int = Field(description="С ошибкой")
    error: str | None = Field(description="Причина остановки или ошибки")


class LatestPositionOut(BaseModel):
    """Последняя позиция запроса в профиле и изменение к предыдущей проверке."""

    query_id: int
    profile_id: int
    checked_at: datetime = Field(description="Когда проверено (UTC)")
    organic_position: int | None = Field(description="Позиция среди органики; нет — не найден")
    actual_position: int | None = Field(description="Позиция среди всех карточек")
    url: str | None = Field(description="Найденная страница сайта")
    depth_pages: int = Field(description="Глубина проверки, страниц")
    has_ai_answer: bool = Field(description="В выдаче был ИИ-ответ")
    cited_in_ai: bool = Field(description="Сайт цитируется в ИИ-ответе")
    site_in_ads: bool = Field(description="Сайт есть в рекламе")
    has_previous: bool = Field(description="Есть предыдущая проверка")
    previous_position: int | None = Field(description="Позиция в предыдущей проверке")
    change: int | None = Field(
        description="Изменение: больше нуля — выросла; нет — одна из позиций не найдена"
    )
