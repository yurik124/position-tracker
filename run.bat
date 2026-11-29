@echo off
rem Запуск «Позиций»: миграции БД, сервер на http://127.0.0.1:8080, открытие браузера.
rem Остановить сервер — Ctrl+C в этом окне.
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv" (
    echo [ОШИБКА] Программа не установлена. Сначала запустите setup.bat
    pause
    exit /b 1
)
if not exist "frontend\dist\index.html" (
    echo [ОШИБКА] Интерфейс не собран. Запустите setup.bat
    pause
    exit /b 1
)

uv run position-tracker serve --open
if errorlevel 1 (
    echo.
    echo [ОШИБКА] Программа завершилась с ошибкой — см. сообщения выше и logs\app.log
    pause
    exit /b 1
)
