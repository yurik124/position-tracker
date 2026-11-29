"""Ключ API jsonseo и баланс.

Ключ хранится в keyring (раздел 3.5). Новый ключ сначала проверяется
бесплатным запросом баланса и только потом сохраняется.
"""

import logging
from collections.abc import Callable

from pydantic import SecretStr

from app.clients.jsonseo.client import JsonSeoClient
from app.clients.jsonseo.http import ApiKeyProvider
from app.core.constants import SECRET_JSONSEO_API_KEY
from app.core.secrets import SecretStore, mask_secret
from app.schemas.jsonseo import ApiKeySaved, ApiKeyStatus, BalanceOut

logger = logging.getLogger(__name__)

JSONSEO_KEY_TITLE = "Ключ API jsonseo"

JsonSeoClientFactory = Callable[[ApiKeyProvider], JsonSeoClient]


def key_status(store: SecretStore) -> ApiKeyStatus:
    """Задан ли ключ, где хранится, маска.

    Args:
        store: Хранилище секретов.
    """
    found = store.lookup(SECRET_JSONSEO_API_KEY)
    if found is None:
        return ApiKeyStatus(configured=False)
    value, source = found
    return ApiKeyStatus(configured=True, source=source, masked=mask_secret(value))


async def get_balance(client: JsonSeoClient) -> BalanceOut:
    """Баланс jsonseo (бесплатный запрос).

    Raises:
        SecretNotSetError: Ключ не задан.
        JsonSeoError: Ошибка API.
    """
    response = await client.balance()
    return BalanceOut(balance=response.balance, currency=response.currency)


async def save_key(
    store: SecretStore, client_factory: JsonSeoClientFactory, key: str
) -> ApiKeySaved:
    """Проверяет ключ запросом баланса и сохраняет его в keyring.

    Args:
        store: Хранилище секретов.
        client_factory: Создаёт клиент jsonseo с заданным ключом.
        key: Новый ключ (пробелы по краям обрезаются).

    Returns:
        Состояние ключа и баланс.

    Raises:
        JsonSeoAuthError: jsonseo не принял ключ — ключ не сохраняется.
        AppError: Хранилище секретов недоступно.
    """
    secret = SecretStr(key.strip())
    balance = await get_balance(client_factory(lambda: secret))
    store.save(SECRET_JSONSEO_API_KEY, secret.get_secret_value())
    logger.info("Ключ API jsonseo проверен и сохранён")
    status = key_status(store)
    return ApiKeySaved(**status.model_dump(), balance=balance)


def delete_key(store: SecretStore) -> ApiKeyStatus:
    """Удаляет ключ из keyring (ключ из ``.env``, если задан, остаётся).

    Returns:
        Состояние ключа после удаления.
    """
    store.delete(SECRET_JSONSEO_API_KEY)
    logger.info("Ключ API jsonseo удалён из хранилища")
    return key_status(store)
