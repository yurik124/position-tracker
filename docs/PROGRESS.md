# ПРОГРЕСС

**Текущая версия:** 0.2.0 (29.11.2026).
**Завершён этап:** 2 — «Клиент jsonseo».
**Следующий этап:** 3 — «Интерфейс MVP».

## Сделано

### Этап 0 — подготовка
- Репозиторий `yurik124/position-tracker` на GitHub (публичный), подключён к Claude.
- Стартовые файлы: README.md, .gitignore, .gitattributes, CLAUDE.md, docs/PROGRESS.md.

### Этап 1 — «Каркас» (v0.1.0)
- **Бэкенд**: структура `backend/app/` по разделу 3.1; конфиг из `.env` (префикс `PT_`,
  только локальный адрес); логи в `logs/app.log` с ротацией; версия в `core/version.py`;
  `GET /api/v1/health` (сервер + БД), `GET /api/v1/version`, документация `/api/v1/docs`.
- **БД**: SQLite в режиме WAL, асинхронный SQLAlchemy 2 (aiosqlite), тип `UTCDateTime`;
  Alembic (режим batch), миграция `0001` — таблица `app_settings`; миграции применяются
  при запуске, перед миграцией — бэкап в `data/backups/` (последние 10).
- **Команда** `uv run position-tracker [serve [--open] | migrate]`.
- **Фронтенд**: React 19, Vite 8, Tailwind 4, TanStack Query, React Router 7, TypeScript 6;
  компоненты в стиле shadcn/ui; меню всех 16 разделов, светлая/тёмная тема, обзор
  (состояние сервера и БД, версия), заглушки разделов; FastAPI раздаёт `frontend/dist`.
- **Качество**: ruff, mypy --strict, pytest (32 теста), ESLint, Prettier, Vitest (7 тестов),
  pre-commit.
- **Скрипты**: `setup.bat`, `run.bat` (открывает браузер), `check.bat` (8 проверок с итогом),
  `Makefile`.
- **CI**: GitHub Actions на Windows при каждом push в `main`: `uv lock --check`,
  `setup.bat`, `check.bat`.
- `docs/INSTRUCTION.md` — копия инструкции; README — установка, запуск, разработка.

### Этап 2 — «Клиент jsonseo» (v0.2.0)
- **Транспорт** `clients/jsonseo/http.py`: POST-форма, `Authorization: Bearer`, общий лимит
  параллельности (5), повторы через tenacity (429 — по `Retry-After` до 120 с; 5xx и сеть —
  1/2/4 с), разбор ошибок в исключения `JsonSeo*Error`; ключ не попадает в логи.
- **Клиент** `clients/jsonseo/client.py` + схемы `schemas.py`: баланс, выдача Яндекса и Google
  (`device` всегда явно, `all=1` по умолчанию, `ai=1` — таймаут 300 с), регионы, подсказки,
  Вордстат (списки, частотность, динамика). Схемы терпимы к изменениям API.
- **Общая модель выдачи** `clients/search_engine.py`: `SearchRequest`, `SerpPage`, `SerpCard`
  (органическая и фактическая позиции), ИИ-ответ, реклама; `SearchEngineClient`
  (`YandexClient`, `GoogleClient` в `clients/jsonseo/engines.py`).
- **Поиск сайта** `services/serp/positions.py`: зеркала, поддомены, `www`, punycode; лучшая
  позиция, все URL сайта, цитирование в ИИ-ответе, реклама.
- **Стоимость** `services/checks/cost.py`: оценка «от — до» по разделу 7.1, фактическая
  стоимость выдачи по правилам списания, `format_rub`.
- **Секреты** `core/secrets.py`: ключ jsonseo в keyring, запасной — `PT_JSONSEO_API_KEY`
  (для Docker); маска для интерфейса.
- **БД**: миграция `0002` — кэш поиска регионов `region_cache` (30 дней).
- **API**: `GET /jsonseo/balance`, `GET /jsonseo/regions`, `GET|PUT|DELETE /settings/jsonseo-key`
  (новый ключ проверяется запросом баланса до сохранения).
- **Фикстуры**: синтетические (`tests/fixtures/jsonseo/synthetic/`) и реальные
  (`.../real/`, сняты `scripts/capture_fixtures.py` на «купить ноутбук», Москва; 0,17 ₽).
- **Тесты**: 136 тестовых функций бэкенда (с параметрами — больше); внешние API — только на фикстурах.

## Принятые решения
- Windows + Docker; Яндекс и Google; один пользователь, сервер только на 127.0.0.1.
- Python + FastAPI + SQLite; React + TypeScript + Vite + Tailwind + shadcn/ui.
- Код пишет Claude в облачной сессии и сам отправляет коммиты. Установка пакетов в облаке
  отключена → код проверяет **CI (GitHub Actions, Windows)**, Claude читает результат через
  `gh` и исправляет. Пользователь проверяет то, что CI не видит: интерфейс, запуск `run.bat`.
- Рабочая папка пользователя — `C:\Projects\position-tracker`.
- Репозиторий **публичный** (решение пользователя); Actions для публичных репозиториев бесплатны.
- Окружение пользователя: Python 3.12.3, uv 0.13, Node.js 26 LTS (через nvm-windows), pnpm 12.
- БД — асинхронный SQLAlchemy + aiosqlite. Даты в БД — UTC (`UTCDateTime`).
- Lock-файлы (`uv.lock`, `frontend/pnpm-lock.yaml`) создаёт пользователь (в облаке нет сети
  к реестрам пакетов) и коммитит сам; CI проверяет, что `uv.lock` актуален.
- TypeScript 6, а не 7: у TypeScript 7 пока нет API, на котором работает typescript-eslint.
- Тестовый клиент FastAPI — через `httpx2` (Starlette объявил `httpx` устаревшим).
- `alembic.ini` — только ASCII: Alembic читает его в кодировке системы (найдено CI на cp1252).
- HTTP-клиент — `httpx2` (и для jsonseo, и для тестов), повторы — `tenacity`.
- Только `clients/` знает формат jsonseo; сервисы работают с общей моделью `SerpPage`.
- По реальным ответам: `ai=1` с `pages>1` работает; у рекламы `page` с нуля, `slot` — число;
  карточка `ad` в выдаче — без URL (подробности в `ads`); устройства Вордстата
  `desktop/phone/tablet`; Яндекс не списывает за `ai=1`, если ответа нет.
- Платные запросы: фикстуры — скрипт пользователя; быстрые проверки — Claude через коннектор
  JSON SEO с подтверждением, лимит 1 ₽ за чат (инструкция, раздел 5.8).
- Фикстуры — на нейтральных запросах (репозиторий публичный): без данных сайта пользователя,
  без ключа и баланса.
- В `.bat` — `chcp 65001` для кириллицы; окончания строк CRLF задаёт `.gitattributes`.

## Известные проблемы и отложенное
- Vitest на Node 26 пишет `ExperimentalWarning: localStorage is not available` — безвредно.
- Доступны новые мажорные версии: React Router 8, Vitest 5, jsdom 31, TypeScript 7,
  `@types/node` 26 — обновление отдельной задачей.
- Типы API во фронтенде пока написаны вручную; генерация из OpenAPI — на этапе 3.
- `ads=1` действует на все запрошенные страницы (доплата за каждую страницу с рекламой);
  «реклама только с 1-й страницы» потребует отдельного запроса — решить на этапе 10.
- Коннектор JSON SEO отдаёт свой формат и, похоже, ПК-выдачу по умолчанию — для сверки
  позиций по устройствам использовать скрипт.
- Сопоставление регионов Google ↔ Яндекс для частотности — этап 6.
- Docker и `update.bat` — этап 16.
