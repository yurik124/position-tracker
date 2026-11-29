@echo off
rem Все проверки перед коммитом: линтеры, типы, тесты бэкенда и фронтенда.
rem Выполняет все шаги, даже если какой-то упал, и в конце печатает итог.
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

set FAILED=0
set FAILED_STEPS=

call :step "ruff — линтер" uv run ruff check
call :step "ruff — форматирование" uv run ruff format --check
call :step "mypy — типы" uv run mypy
call :step "pytest — тесты бэкенда" uv run pytest
call :step "TypeScript — типы" pnpm --dir frontend typecheck
call :step "ESLint — линтер" pnpm --dir frontend lint
call :step "Prettier — форматирование" pnpm --dir frontend format:check
call :step "Vitest — тесты фронтенда" pnpm --dir frontend test

echo.
if !FAILED! equ 0 (
    echo === Все проверки пройдены ===
    exit /b 0
)
echo === Не пройдено проверок: !FAILED! ===
echo !FAILED_STEPS!
exit /b 1

rem Выполняет одну проверку: %1 — название, остальное — команда.
:step
set "STEP_NAME=%~1"
echo.
echo === !STEP_NAME! ===
shift
call %1 %2 %3 %4 %5 %6 %7 %8 %9
if errorlevel 1 (
    set /a FAILED+=1
    set "FAILED_STEPS=!FAILED_STEPS!  - !STEP_NAME!"
    echo [ОШИБКА] !STEP_NAME!
)
exit /b 0
