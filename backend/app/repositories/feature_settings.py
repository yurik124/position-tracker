"""Доступ к значениям модулей на уровнях."""

from collections.abc import Collection

from sqlalchemy import delete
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
