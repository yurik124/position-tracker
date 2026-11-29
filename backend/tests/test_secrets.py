"""Тесты хранения секретов (keyring подменяется — настоящее хранилище не трогается)."""

from pathlib import Path

import keyring
import pytest
from keyring.errors import KeyringError, PasswordDeleteError
from pydantic import SecretStr

from app.core.config import Settings
from app.core.constants import KEYRING_SERVICE_NAME, SECRET_JSONSEO_API_KEY
from app.core.exceptions import AppError, SecretNotSetError
from app.core.secrets import (
    KeyringBackend,
    SecretSource,
    SecretStore,
    create_secret_store,
    mask_secret,
)


class MemoryBackend:
    """Хранилище в памяти вместо keyring."""

    def __init__(self) -> None:
        self.values: dict[str, str] = {}

    def get(self, name: str) -> str | None:
        return self.values.get(name)

    def set(self, name: str, value: str) -> None:
        self.values[name] = value

    def delete(self, name: str) -> None:
        self.values.pop(name, None)


def test_lookup_prefers_keyring() -> None:
    backend = MemoryBackend()
    backend.set("key", "from-keyring")
    store = SecretStore(backend, fallback={"key": SecretStr("from-env")})

    found = store.lookup("key")

    assert found is not None
    assert found[0].get_secret_value() == "from-keyring"
    assert found[1] is SecretSource.KEYRING


def test_lookup_falls_back_to_env() -> None:
    store = SecretStore(MemoryBackend(), fallback={"key": SecretStr("from-env")})

    found = store.lookup("key")

    assert found is not None
    assert found[0].get_secret_value() == "from-env"
    assert found[1] is SecretSource.ENV


@pytest.mark.parametrize("fallback", [None, SecretStr("")])
def test_lookup_missing(fallback: SecretStr | None) -> None:
    store = SecretStore(MemoryBackend(), fallback={"key": fallback})
    assert store.lookup("key") is None


def test_require_raises_when_missing() -> None:
    store = SecretStore(MemoryBackend())
    with pytest.raises(SecretNotSetError, match="Ключ API jsonseo не задан"):
        store.require("key", "Ключ API jsonseo")


def test_save_strips_and_delete() -> None:
    backend = MemoryBackend()
    store = SecretStore(backend)

    store.save("key", "  secret  ")
    assert store.require("key", "Ключ").get_secret_value() == "secret"

    store.delete("key")
    assert store.lookup("key") is None


@pytest.mark.parametrize(
    ("raw", "masked"),
    [("abcdefghijklmnop", "abcd…mnop"), ("short", "•••••"), ("", "")],
)
def test_mask_secret(raw: str, masked: str) -> None:
    assert mask_secret(SecretStr(raw)) == masked


def test_secret_str_hides_value_in_repr() -> None:
    assert "secret" not in repr(SecretStr("secret"))


def test_create_secret_store_uses_settings_fallback(tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path, jsonseo_api_key=SecretStr("env-key"))
    store = create_secret_store(settings, backend=MemoryBackend())

    found = store.lookup(SECRET_JSONSEO_API_KEY)

    assert found is not None
    assert found[0].get_secret_value() == "env-key"


# --- KeyringBackend: функции keyring подменяются ---


def test_keyring_backend_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    storage: dict[tuple[str, str], str] = {}

    def fake_set(service: str, name: str, value: str) -> None:
        storage[(service, name)] = value

    def fake_get(service: str, name: str) -> str | None:
        return storage.get((service, name))

    def fake_delete(service: str, name: str) -> None:
        if (service, name) not in storage:
            raise PasswordDeleteError("нет")
        del storage[(service, name)]

    monkeypatch.setattr(keyring, "set_password", fake_set)
    monkeypatch.setattr(keyring, "get_password", fake_get)
    monkeypatch.setattr(keyring, "delete_password", fake_delete)
    backend = KeyringBackend()

    backend.set("key", "value")
    assert storage == {(KEYRING_SERVICE_NAME, "key"): "value"}
    assert backend.get("key") == "value"
    backend.delete("key")
    backend.delete("key")  # повторное удаление — не ошибка
    assert backend.get("key") is None


def test_keyring_backend_unavailable(monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*_args: str) -> None:
        raise KeyringError("нет хранилища")

    monkeypatch.setattr(keyring, "get_password", broken)
    monkeypatch.setattr(keyring, "set_password", broken)
    monkeypatch.setattr(keyring, "delete_password", broken)
    backend = KeyringBackend()

    assert backend.get("key") is None
    with pytest.raises(AppError, match="В Docker задайте его в файле"):
        backend.set("key", "value")
    with pytest.raises(AppError, match="хранилище учётных данных недоступно"):
        backend.delete("key")
