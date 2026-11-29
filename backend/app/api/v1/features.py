"""Маршруты модулей-переключателей."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import SessionDep
from app.core.features import Feature, FeatureScope
from app.schemas.features import FeaturesResponse, FeatureValueIn
from app.services import features as features_service

router = APIRouter(prefix="/features", tags=["Модули"])


@router.get("", summary="Модули и их значения")
async def get_features(
    session: SessionDep,
    project_id: Annotated[int | None, Query(description="Проект")] = None,
    profile_id: Annotated[int | None, Query(description="Профиль (проект — из него)")] = None,
) -> FeaturesResponse:
    """Итоговые значения модулей: глобально, для проекта или для профиля."""
    return await features_service.get_features(
        session, project_id=project_id, profile_id=profile_id
    )


@router.put("/{scope}/{scope_id}/{feature}", summary="Задать значение модуля на уровне")
async def set_feature(
    session: SessionDep,
    scope: FeatureScope,
    scope_id: int,
    feature: Feature,
    payload: FeatureValueIn,
) -> FeaturesResponse:
    """Вкл. / выкл. / ``null`` — «как у родителя». Глобальный уровень — ``scope_id`` = 0."""
    return await features_service.set_feature(session, scope, scope_id, feature, payload.enabled)
