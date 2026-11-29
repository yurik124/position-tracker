# ПРОГРЕСС

**Текущая версия:** 0.1.0 (29.11.2026).
**Завершён этап:** 1 — «Каркас».
**Следующий этап:** 2 — «Клиент jsonseo».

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
- В `.bat` — `chcp 65001` для кириллицы; окончания строк CRLF задаёт `.gitattributes`.

## Известные проблемы и отложенное
- Vitest на Node 26 пишет `ExperimentalWarning: localStorage is not available` — безвредно.
- Доступны новые мажорные версии: React Router 8, Vitest 5, jsdom 31, TypeScript 7,
  `@types/node` 26 — обновление отдельной задачей.
- Типы API во фронтенде пока написаны вручную; генерация из OpenAPI — на этапе 3.
- Клиент jsonseo (этап 2): решить `httpx` или `httpx2`.
- Docker и `update.bat` — этап 16.
