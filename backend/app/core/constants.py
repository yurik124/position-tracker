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

# Префикс переменных окружения и имя файла с ними.
ENV_PREFIX: Final = "PT_"
ENV_FILE_NAME: Final = ".env"

# Папки по умолчанию (относительно корня репозитория).
DEFAULT_DATA_DIR_NAME: Final = "data"
DEFAULT_LOGS_DIR_NAME: Final = "logs"

# Логи: файл, ротация по размеру.
LOG_FILE_NAME: Final = "app.log"
LOG_MAX_BYTES: Final = 5 * 1024 * 1024
LOG_BACKUP_COUNT: Final = 5
LOG_FORMAT: Final = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"

# Часовой пояс для отображения дат в интерфейсе (в БД — UTC).
DISPLAY_TIMEZONE: Final = "Europe/Moscow"
