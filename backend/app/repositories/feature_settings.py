"""Доступ к значениям модулей на уровнях."""

from collections.abc import Collection

from sqlalchemy import and_, delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import FeatureScope, FeatureSetting


async def delete_for_scope(
    session: AsyncSession, scope: FeatureScope, scope_ids: Collection[int]
) -> None:
    """Удаляет значения модулей объектов уровня (без commit).

    Внешнего ключа у ``feature_settings`` нет, поэтому при удалении проекта,
    профиля или группы их значения удаляются этой функцией.

    Args:
        session: Сессия БД.
        scope: Уровень.
        scope_ids: ID объектов уровня.
    """
    if not scope_ids:
        return
    await session.execute(
        delete(FeatureSetting).where(
            FeatureSetting.scope == scope, FeatureSetting.scope_id.in_(scope_ids)
        )
    )


async def list_for_scopes(
    session: AsyncSession, scopes: Collection[tuple[FeatureScope, int]]
) -> list[FeatureSetting]:
    """Значения модулей на перечисленных уровнях.

    Args:
        session: Сессия БД.
        scopes: Пары «уровень, ID объекта».
    """
    if not scopes:
        return []
    conditions = [
        and_(FeatureSetting.scope == scope, FeatureSetting.scope_id == scope_id)
        for scope, scope_id in scopes
    ]
    rows = await session.execute(select(FeatureSetting).where(or_(*conditions)))
    return list(rows.scalars())


async def set_value(
    session: AsyncSession, scope: FeatureScope, scope_id: int, feature: str, enabled: bool | None
) -> None:
    """Задаёт значение модуля на уровне (без commit).

    Args:
        session: Сессия БД.
        scope: Уровень.
        scope_id: ID объекта уровня.
        feature: Модуль.
        enabled: ``True``/``False`` — явное значение, ``None`` — «как у родителя»
            (запись удаляется).
    """
    statement = select(FeatureSetting).where(
        FeatureSetting.scope == scope,
        FeatureSetting.scope_id == scope_id,
        FeatureSetting.feature == feature,
    )
    setting = (await session.execute(statement)).scalar_one_or_none()
    if enabled is None:
        if setting is not None:
            await session.delete(setting)
        return
    if setting is None:
        session.add(
            FeatureSetting(scope=scope, scope_id=scope_id, feature=feature, enabled=enabled)
        )
    else:
        setting.enabled = enabled
