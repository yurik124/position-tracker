"""Схемы API модулей-переключателей."""

from pydantic import BaseModel, Field

from app.core.features import Feature, FeatureScope, FeatureSource


class FeatureStateOut(BaseModel):
    """Модуль: описание, итоговое значение и значения на уровнях."""

    feature: Feature = Field(description="Модуль")
    title: str = Field(description="Название")
    description: str = Field(description="Что делает")
    cost: str = Field(description="Стоимость")
    default: bool = Field(description="Значение по умолчанию")
    scopes: list[FeatureScope] = Field(description="Уровни, на которых модуль настраивается")
    enabled: bool = Field(description="Итоговое значение")
    source: FeatureSource = Field(description="Откуда взято итоговое значение")
    values: dict[FeatureScope, bool] = Field(
        description="Явные значения на уровнях; уровня нет — «как у родителя»"
    )


class FeaturesResponse(BaseModel):
    """Модули для контекста: глобально, проект или профиль."""

    project_id: int | None = Field(description="Проект (если задан)")
    profile_id: int | None = Field(description="Профиль (если задан)")
    features: list[FeatureStateOut] = Field(description="Модули")


class FeatureValueIn(BaseModel):
    """Значение модуля на уровне."""

    enabled: bool | None = Field(description="Вкл. / выкл. / null — «как у родителя»")
