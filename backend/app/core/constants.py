"""Константы приложения.

Здесь только то, что не настраивается пользователем. Регионы, глубина,
поисковые системы и пороги задаются в интерфейсе и хранятся в БД.
"""

from decimal import Decimal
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

# Схема OpenAPI для генерации типов фронтенда (относительно корня репозитория, не в git).
OPENAPI_SCHEMA_FILE_NAME: Final = "frontend/openapi.json"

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

# --- API jsonseo.ru (сверено с https://jsonseo.ru/docs, 29.11.2026) ---

JSONSEO_BASE_URL: Final = "https://jsonseo.ru/api"

# Цены jsonseo, ₽. Деньги — только Decimal.
JSONSEO_PRICE_SERP_PAGE: Final = Decimal("0.01")  # страница выдачи /yandex, /google
JSONSEO_PRICE_AI_ANSWER: Final = Decimal("0.01")  # ИИ-ответ, только если пришёл
JSONSEO_PRICE_ADS_PAGE: Final = Decimal("0.002")  # страница, на которой есть реклама
JSONSEO_PRICE_SUGGEST: Final = Decimal("0.01")  # /yandex/suggest, /google/suggest
JSONSEO_PRICE_WORDSTAT: Final = Decimal("0.01")  # /wordstat, /frequency, /graph

# Глубина выдачи: страниц на запрос (1 страница = 10 результатов, максимум топ-200).
JSONSEO_MIN_PAGES: Final = 1
JSONSEO_MAX_PAGES: Final = 20
JSONSEO_RESULTS_PER_PAGE: Final = 10

# Таймауты HTTP, секунды. С ai=1 ответ генерируется до минуты, документация советует ≥ 5 минут.
JSONSEO_TIMEOUT_SECONDS: Final = 60.0
JSONSEO_AI_TIMEOUT_SECONDS: Final = 300.0
JSONSEO_CONNECT_TIMEOUT_SECONDS: Final = 15.0

# Одновременных запросов к jsonseo по умолчанию (позже — из настроек в интерфейсе).
JSONSEO_DEFAULT_CONCURRENCY: Final = 5

# Повторы при 429 / 502 / 503 и сетевых сбоях.
JSONSEO_MAX_ATTEMPTS: Final = 4  # первая попытка + 3 повтора
JSONSEO_BACKOFF_INITIAL_SECONDS: Final = 1.0
JSONSEO_BACKOFF_MAX_SECONDS: Final = 30.0
JSONSEO_RETRY_AFTER_DEFAULT_SECONDS: Final = 5.0  # если 429 пришёл без Retry-After
JSONSEO_RETRY_AFTER_MAX_SECONDS: Final = 120.0  # дольше не ждём — ошибка

# Подсказки и регионы: ограничения API.
JSONSEO_YANDEX_SUGGEST_MAX: Final = 50
JSONSEO_GOOGLE_SUGGEST_MAX: Final = 15
JSONSEO_REGIONS_MAX: Final = 30

# Профили проверки: значения формы конструктора, пока пользователь не задал свои
# (хранятся в app_settings, меняются в интерфейсе).
PROFILE_DEFAULTS_SETTING_KEY: Final = "profile_defaults"
DEFAULT_PROFILE_DEPTH_PAGES: Final = 10
# Сколько зеркал можно указать у проекта.
PROJECT_MAX_MIRRORS: Final = 50

# Запросы: постраничный вывод и разбиение длинных списков ID для SQLite.
QUERIES_PAGE_SIZE_DEFAULT: Final = 100
QUERIES_PAGE_SIZE_MAX: Final = 1000
# Сколько запросов можно добавить или изменить за один вызов API.
QUERIES_BATCH_MAX: Final = 50_000
# SQLite ограничивает число параметров запроса — длинные IN (...) делим на части.
SQL_IN_CHUNK_SIZE: Final = 500

# Импорт запросов из CSV/XLSX.
IMPORT_MAX_FILE_BYTES: Final = 10 * 1024 * 1024
IMPORT_MAX_ROWS: Final = QUERIES_BATCH_MAX
IMPORT_PREVIEW_ROWS: Final = 20
# Разобранный файл ждёт импорта в памяти не дольше часа; хранятся последние несколько.
IMPORT_UPLOAD_TTL_SECONDS: Final = 3600
IMPORT_UPLOADS_KEEP: Final = 5

# Ход проверки (SSE): как часто отправлять состояние запуска, секунды.
CHECK_EVENTS_INTERVAL_SECONDS: Final = 1.0

# Хранилище секретов (keyring — Диспетчер учётных данных Windows).
KEYRING_SERVICE_NAME: Final = "position-tracker"
SECRET_JSONSEO_API_KEY: Final = "jsonseo_api_key"

# Кэш поиска регионов (/yandex/regions, /google/regions): регионы почти не меняются.
REGION_CACHE_TTL_DAYS: Final = 30
REGION_QUERY_MIN_LENGTH: Final = 2
REGION_QUERY_MAX_LENGTH: Final = 100
