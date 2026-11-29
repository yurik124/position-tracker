"""Конфигурация приложения из переменных окружения и файла ``.env``.

Здесь только параметры запуска (адрес, порт, папки, уровень логов).
Пользовательские настройки (проекты, профили, модули) хранятся в БД.
Секреты (ключ jsonseo и т. п.) — в keyring, не здесь.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.constants import (
    ALLOWED_HOSTS,
    BACKUPS_DIR_NAME,
    DB_FILE_NAME,
    DEFAULT_DATA_DIR_NAME,
    DEFAULT_HOST,
    DEFAULT_LOGS_DIR_NAME,
    DEFAULT_PORT,
    ENV_FILE_NAME,
    ENV_PREFIX,
    FRONTEND_DIST_DIR_NAME,
)

# Корень репозитория: backend/app/core/config.py → четыре уровня вверх.
# Проект ставится через uv в режиме editable, поэтому путь указывает на исходники.
ROOT_DIR = Path(__file__).resolve().parents[3]

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]


class Settings(BaseSettings):
    """Параметры запуска приложения.

    Значения берутся из переменных окружения с префиксом ``PT_``
    и из файла ``.env`` в корне репозитория.
    """

    model_config = SettingsConfigDict(
        env_prefix=ENV_PREFIX,
        env_file=ROOT_DIR / ENV_FILE_NAME,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    host: str = Field(default=DEFAULT_HOST, description="Адрес сервера")
    port: int = Field(default=DEFAULT_PORT, ge=1, le=65535, description="Порт сервера")
    log_level: LogLevel = Field(default="INFO", description="Уровень логов")
    data_dir: Path = Field(
        default=ROOT_DIR / DEFAULT_DATA_DIR_NAME, description="Папка с БД и данными"
    )
    frontend_dist_dir: Path = Field(
        default=ROOT_DIR / FRONTEND_DIST_DIR_NAME,
        description="Папка собранного фронтенда (pnpm build)",
    )
    logs_dir: Path = Field(default=ROOT_DIR / DEFAULT_LOGS_DIR_NAME, description="Папка логов")
    jsonseo_api_key: SecretStr | None = Field(
        default=None,
        description="Запасной ключ jsonseo (для Docker); обычно ключ хранится в keyring",
    )

    @field_validator("host")
    @classmethod
    def _host_must_be_local(cls, value: str) -> str:
        """Разрешает только локальный адрес: программа однопользовательская."""
        if value not in ALLOWED_HOSTS:
            allowed = ", ".join(sorted(ALLOWED_HOSTS))
            msg = f"PT_HOST={value} запрещён: сервер слушает только локальный адрес ({allowed})"
            raise ValueError(msg)
        return value

    @field_validator("data_dir", "logs_dir", "frontend_dist_dir")
    @classmethod
    def _resolve_relative(cls, value: Path) -> Path:
        """Относительные пути считаются от корня репозитория."""
        return value if value.is_absolute() else (ROOT_DIR / value).resolve()

    @property
    def database_path(self) -> Path:
        """Путь к файлу БД SQLite."""
        return self.data_dir / DB_FILE_NAME

    @property
    def database_url(self) -> str:
        """Адрес БД для SQLAlchemy (асинхронный драйвер aiosqlite)."""
        return f"sqlite+aiosqlite:///{self.database_path.as_posix()}"

    @property
    def backups_dir(self) -> Path:
        """Папка локальных бэкапов БД."""
        return self.data_dir / BACKUPS_DIR_NAME


@lru_cache
def get_settings() -> Settings:
    """Возвращает настройки (читаются один раз за запуск).

    Используется как зависимость FastAPI: ``Depends(get_settings)``.
    В тестах кэш сбрасывается через ``get_settings.cache_clear()``.

    Returns:
        Объект настроек.
    """
    return Settings()
