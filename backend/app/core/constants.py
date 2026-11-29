"""Константы приложения.

Здесь только то, что не настраивается пользователем. Регионы, глубина,
поисковые системы и пороги задаются в интерфейсе и хранятся в БД.
"""

from typing import Final

APP_NAME: Final = "Позиции"

# Сервер слушает только локальный адрес: пользователь один, авторизации нет.
DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT: Final = 8080
ALLOWED_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})

API_V1_PREFIX: Final = "/api/v1"

# Через сколько секунд после старта открыть браузер (run.bat): сервер должен успеть запуститься.
BROWSER_OPEN_DELAY_SECONDS: Final = 1.5

# Префикс переменных окружения и имя файла с ними.
ENV_PREFIX: Final = "PT_"
ENV_FILE_NAME: Final = ".env"

# Папки по умолчанию (относительно корня репозитория).
DEFAULT_DATA_DIR_NAME: Final = "data"
DEFAULT_LOGS_DIR_NAME: Final = "logs"

# Собранный фронтенд (относительно корня репозитория).
FRONTEND_DIST_DIR_NAME: Final = "frontend/dist"
FRONTEND_INDEX_FILE: Final = "index.html"

# База данных SQLite (лежит в папке данных).
DB_FILE_NAME: Final = "positions.db"
SQLITE_BUSY_TIMEOUT_MS: Final = 5000

# Миграции: файл настроек Alembic в корне репозитория.
ALEMBIC_INI_NAME: Final = "alembic.ini"

# Локальные бэкапы БД перед миграцией (в папке данных).
BACKUPS_DIR_NAME: Final = "backups"
PRE_MIGRATION_BACKUP_PREFIX: Final = "pre-migration-"
PRE_MIGRATION_BACKUPS_KEEP: Final = 10

# Логи: файл, ротация по размеру.
LOG_FILE_NAME: Final = "app.log"
LOG_MAX_BYTES: Final = 5 * 1024 * 1024
LOG_BACKUP_COUNT: Final = 5
LOG_FORMAT: Final = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"

# Часовой пояс для отображения дат в интерфейсе (в БД — UTC).
DISPLAY_TIMEZONE: Final = "Europe/Moscow"
