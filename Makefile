# Команды для Linux/macOS и Docker (на Windows — setup.bat, run.bat, check.bat).

.PHONY: setup run check dev-backend dev-frontend

setup:  ## Установить зависимости, собрать интерфейс, применить миграции
	test -f .env || cp .env.example .env
	uv sync
	pnpm --dir frontend install
	pnpm --dir frontend build
	uv run position-tracker migrate

run:  ## Запустить программу
	uv run position-tracker serve

check:  ## Все проверки: линтеры, типы, тесты
	uv run ruff check
	uv run ruff format --check
	uv run mypy
	uv run pytest
	pnpm --dir frontend typecheck
	pnpm --dir frontend lint
	pnpm --dir frontend format:check
	pnpm --dir frontend test

dev-backend:  ## Режим разработки: бэкенд
	uv run position-tracker serve

dev-frontend:  ## Режим разработки: фронтенд с горячей перезагрузкой (http://127.0.0.1:5173)
	pnpm --dir frontend dev
