"""Схемы API профилей проверки и конструктора профилей."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.clients.search_engine import Device, SearchEngine
from app.core.constants import JSONSEO_MAX_PAGES, JSONSEO_MIN_PAGES
from app.models.check_profile import PROFILE_NAME_MAX_LENGTH, REGION_NAME_MAX_LENGTH

_DEPTH_DESCRIPTION = "Глубина: страниц по 10 результатов (1–20)"


class ProfileSettings(BaseModel):
    """Настройки профиля, общие для ввода и вывода."""

    engine: SearchEngine = Field(description="Поисковая система")
    device: Device = Field(description="Устройство (планшет — только Яндекс)")
    region_id: int = Field(ge=0, description="Код региона: lr Яндекса или ID региона Google")
    region_name: str = Field(
        min_length=1, max_length=REGION_NAME_MAX_LENGTH, description="Название региона"
    )
    depth_pages: int = Field(
        ge=JSONSEO_MIN_PAGES, le=JSONSEO_MAX_PAGES, description=_DEPTH_DESCRIPTION
    )
    break_domain: bool = Field(
        default=False,
        description="Экономный режим: дешевле, но скрывает выдачу ниже сайта",
    )
    is_active: bool = Field(default=True, description="Профиль участвует в проверках")


class ProfileIn(ProfileSettings):
    """Профиль для создания и изменения."""

    name: str | None = Field(
        default=None,
        max_length=PROFILE_NAME_MAX_LENGTH,
        description="Название; пусто — «Яндекс · ПК · Москва»",
    )


class ProfileOut(ProfileSettings):
    """Профиль проверки."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    name: str = Field(description="Название профиля")
    created_at: datetime = Field(description="Когда создан (UTC)")
    queries_count: int = Field(description="Сколько запросов проверяется в профиле")


class BuilderRegion(BaseModel):
    """Регион для конструктора: у Яндекса и Google свои коды регионов."""

    engine: SearchEngine = Field(description="Поисковая система")
    id: int = Field(ge=0, description="Код региона в этой ПС")
    name: str = Field(min_length=1, max_length=REGION_NAME_MAX_LENGTH, description="Название")


class ProfileBatchIn(BaseModel):
    """Конструктор: профили из всех сочетаний «регион × устройство».

    Например, Москва и Россия для Яндекса, Москва для Google, ПК и мобильные —
    шесть профилей. Регион задаёт и поисковую систему.
    """

    regions: list[BuilderRegion] = Field(min_length=1, description="Регионы (с ПС)")
    devices: list[Device] = Field(min_length=1, description="Устройства")
    depth_pages: int = Field(
        ge=JSONSEO_MIN_PAGES, le=JSONSEO_MAX_PAGES, description=_DEPTH_DESCRIPTION
    )
    break_domain: bool = Field(default=False, description="Экономный режим")


class SkippedProfile(BaseModel):
    """Сочетание, для которого профиль не создан."""

    name: str = Field(description="Название профиля")
    reason: str = Field(description="Почему пропущен")


class ProfileBatchOut(BaseModel):
    """Результат конструктора."""

    created: list[ProfileOut] = Field(description="Созданные профили")
    skipped: list[SkippedProfile] = Field(description="Пропущенные сочетания")


class ProfileDefaults(BaseModel):
    """Значения формы конструктора по умолчанию (настраиваются)."""

    engines: list[SearchEngine] = Field(min_length=1, description="Поисковые системы")
    devices: list[Device] = Field(min_length=1, description="Устройства")
    depth_pages: int = Field(
        ge=JSONSEO_MIN_PAGES, le=JSONSEO_MAX_PAGES, description=_DEPTH_DESCRIPTION
    )
    break_domain: bool = Field(default=False, description="Экономный режим")
