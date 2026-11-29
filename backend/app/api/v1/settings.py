"""Маршруты настроек: ключ API jsonseo, значения конструктора профилей."""

from fastapi import APIRouter

from app.api.deps import JsonSeoClientFactoryDep, SecretStoreDep, SessionDep
from app.schemas.jsonseo import ApiKeyIn, ApiKeySaved, ApiKeyStatus
from app.schemas.profiles import ProfileDefaults
from app.services import account as account_service
from app.services import profiles as profiles_service

router = APIRouter(prefix="/settings", tags=["Настройки"])


@router.get("/jsonseo-key", summary="Состояние ключа API jsonseo")
def get_key(store: SecretStoreDep) -> ApiKeyStatus:
    """Задан ли ключ, где хранится и его маска (сам ключ не отдаётся)."""
    return account_service.key_status(store)


@router.put("/jsonseo-key", summary="Проверить и сохранить ключ API jsonseo")
async def put_key(
    payload: ApiKeyIn, store: SecretStoreDep, factory: JsonSeoClientFactoryDep
) -> ApiKeySaved:
    """Проверяет ключ запросом баланса (бесплатно) и сохраняет в хранилище Windows."""
    return await account_service.save_key(store, factory, payload.key)


@router.delete("/jsonseo-key", summary="Удалить ключ API jsonseo")
def delete_key(store: SecretStoreDep) -> ApiKeyStatus:
    """Удаляет ключ из хранилища Windows."""
    return account_service.delete_key(store)


@router.get("/profile-defaults", summary="Значения конструктора профилей")
async def get_profile_defaults(session: SessionDep) -> ProfileDefaults:
    """ПС, устройства, глубина и экономный режим, с которыми открывается конструктор."""
    return await profiles_service.get_defaults(session)


@router.put("/profile-defaults", summary="Сохранить значения конструктора профилей")
async def put_profile_defaults(session: SessionDep, payload: ProfileDefaults) -> ProfileDefaults:
    """Сохраняет значения конструктора по умолчанию."""
    return await profiles_service.save_defaults(session, payload)
