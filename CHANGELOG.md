# Журнал изменений

Формат — [Keep a Changelog](https://keepachangelog.com/ru/1.1.0/), версии — [SemVer](https://semver.org/lang/ru/).

## [0.1.0] — 2026-11-29

Этап 1 — «Каркас».

### Добавлено
- Каркас бэкенда: FastAPI, настройки из `.env`, логи с ротацией, версия приложения.
- API: `GET /api/v1/health` (состояние сервера и БД), `GET /api/v1/version`, документация `/api/v1/docs`.
- База данных SQLite (режим WAL), асинхронный SQLAlchemy, миграции Alembic с автоматическим
  применением при запуске и бэкапом БД перед миграцией.
- Команда `position-tracker`: `serve` (с флагом `--open`) и `migrate`.
- Интерфейс: меню всех разделов, светлая и тёмная тема, страница «Обзор» с состоянием
  программы, заглушки разделов. Сервер раздаёт собранный интерфейс.
- Скрипты Windows: `setup.bat`, `run.bat`, `check.bat`; `Makefile` для Linux/Docker.
- Проверки качества: ruff, mypy, pytest, ESLint, Prettier, Vitest, pre-commit.
- CI в GitHub Actions на Windows: установка и все проверки при каждом push.

### Исправлено
- Запуск на Windows с кодировкой, отличной от cp1251: `alembic.ini` теперь только в ASCII.

[0.1.0]: https://github.com/yurik124/position-tracker/releases/tag/v0.1.0
