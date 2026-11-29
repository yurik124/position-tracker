"""Хранение секретов: ключ jsonseo, пароли, токены.

Основное хранилище — ``keyring`` (на Windows — Диспетчер учётных данных).
Запасной вариант — переменная окружения / ``.env`` (нужно для Docker,
где keyring недоступен). Секреты не пишутся в БД, логи и бэкапы.
"""

import logging
from collections.abc import Mapping
from enum import StrEnum
from typing import Protocol

import keyring
from keyring.errors import KeyringError, PasswordDeleteError
from pydantic import SecretStr

from app.core.config import Settings
from app.core.constants import KEYRING_SERVICE_NAME, SECRET_JSONSEO_API_KEY
from app.core.exceptions import AppError, SecretNotSetError

logger = logging.getLogger(__name__)

# Сколько символов секрета показывать в маске с каждой стороны.
_MASK_VISIBLE_CHARS = 4


class SecretSource(StrEnum):
    """Откуда взят секрет."""

    KEYRING = "keyring"
    ENV = "env"


class SecretBackend(Protocol):
    """Хранилище секретов «имя → значение»."""

    def get(self, name: str) -> str | None:
        """Возвращает значение или ``None``, если секрета нет."""
        ...

    def set(self, name: str, value: str) -> None:
        """Сохраняет значение."""
        ...

    def delete(self, name: str) -> None:
        """Удаляет значение (если его нет — ничего не делает)."""
        ...


class KeyringBackend:
    """Хранилище в ``keyring`` (Диспетчер учётных данных Windows).

    Args:
        service: Имя сервиса в хранилище, общее для всех секретов программы.
    """

    def __init__(self, service: str = KEYRING_SERVICE_NAME) -> None:
        """Создаёт хранилище для сервиса ``service``."""
        self._service = service

    def get(self, name: str) -> str | None:
        """Возвращает значение; при недоступном keyring — ``None`` с записью в лог."""
        try:
            return keyring.get_password(self._service, name)
        except KeyringError as exc:
            logger.warning("Хранилище секретов недоступно (чтение «%s»): %s", name, exc)
            return None

    def set(self, name: str, value: str) -> None:
        """Сохраняет значение.

        Raises:
            AppError: Хранилище секретов недоступно (например, в Docker).
        """
        try:
            keyring.set_password(self._service, name, value)
        except KeyringError as exc:
            msg = (
                "Не удалось сохранить секрет: хранилище учётных данных недоступно. "
                "В Docker задайте его в файле .env."
            )
            raise AppError(msg) from exc

    def delete(self, name: str) -> None:
        """Удаляет значение; отсутствие секрета ошибкой не считается.

        Raises:
            AppError: Хранилище секретов недоступно.
        """
        try:
            keyring.delete_password(self._service, name)
        except PasswordDeleteError:
            return
        except KeyringError as exc:
            msg = "Не удалось удалить секрет: хранилище учётных данных недоступно."
            raise AppError(msg) from exc


class MemoryBackend:
    """Хранилище в памяти — для тестов (настоящий keyring не трогается)."""

    def __init__(self) -> None:
        """Создаёт пустое хранилище."""
        self.values: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        """Возвращает значение или ``None``."""
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        """Сохраняет значение."""
        self.values[name] = value

    def delete(self, name: str) -> None:
        """Удаляет значение, если оно есть."""
        self.values.pop(name, None)


class SecretStore:
    """Доступ к секретам: сначала keyring, затем запасные значения из окружения.

    Args:
        backend: Основное хранилище (keyring или подмена в тестах).
        fallback: Запасные значения «имя → значение» (из ``.env``).
    """

    def __init__(
        self, backend: SecretBackend, fallback: Mapping[str, SecretStr | None] | None = None
    ) -> None:
        """Создаёт доступ к секретам."""
        self._backend = backend
        self._fallback = dict(fallback or {})

    def lookup(self, name: str) -> tuple[SecretStr, SecretSource] | None:
        """Ищет секрет.

        Args:
            name: Имя секрета (константа ``SECRET_*``).

        Returns:
            Значение и источник или ``None``, если секрет нигде не задан.
        """
        stored = self._backend.get(name)
        if stored:
            return SecretStr(stored), SecretSource.KEYRING
        env_value = self._fallback.get(name)
        if env_value is not None and env_value.get_secret_value():
            return env_value, SecretSource.ENV
        return None

    def require(self, name: str, title: str) -> SecretStr:
        """Возвращает секрет или выбрасывает понятную ошибку.

        Args:
            name: Имя секрета.
            title: Название для сообщения, например «Ключ API jsonseo».

        Raises:
            SecretNotSetError: Секрет не задан.
        """
        found = self.lookup(name)
        if found is None:
            msg = f"{title} не задан. Укажите его в «Настройках»."
            raise SecretNotSetError(msg)
        return found[0]

    def save(self, name: str, value: str) -> None:
        """Сохраняет секрет в keyring (пробелы по краям обрезаются)."""
        self._backend.set(name, value.strip())

    def delete(self, name: str) -> None:
        """Удаляет секрет из keyring (значение из ``.env`` остаётся)."""
        self._backend.delete(name)


def mask_secret(value: SecretStr) -> str:
    """Маскирует секрет для показа в интерфейсе: ``abcd…wxyz``.

    Короткие значения скрываются полностью.
    """
    raw = value.get_secret_value()
    if len(raw) <= _MASK_VISIBLE_CHARS * 2:
        return "•" * len(raw)
    return f"{raw[:_MASK_VISIBLE_CHARS]}…{raw[-_MASK_VISIBLE_CHARS:]}"


def create_secret_store(settings: Settings, backend: SecretBackend | None = None) -> SecretStore:
    """Создаёт доступ к секретам с запасными значениями из настроек запуска.

    Args:
        settings: Настройки запуска (запасной ключ ``PT_JSONSEO_API_KEY``).
        backend: Основное хранилище; по умолчанию — keyring.

    Returns:
        Готовый ``SecretStore``.
    """
    return SecretStore(
        backend or KeyringBackend(),
        fallback={SECRET_JSONSEO_API_KEY: settings.jsonseo_api_key},
    )
