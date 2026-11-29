"""Доступ к глобальным настройкам (таблица app_settings)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.app_setting import AppSetting


async def get_value(session: AsyncSession, key: str) -> object:
    """Значение настройки или ``None``, если она не задана.

    Args:
        session: Сессия БД.
        key: Ключ настройки.
    """
    setting = await session.get(AppSetting, key)
    return None if setting is None else setting.value


async def set_value(session: AsyncSession, key: str, value: object) -> None:
    """Создаёт или меняет настройку (без commit).

    Args:
        session: Сессия БД.
        key: Ключ настройки.
        value: Значение, сериализуемое в JSON.
    """
    setting = await session.get(AppSetting, key)
    if setting is None:
        session.add(AppSetting(key=key, value=value))
    else:
        setting.value = value
