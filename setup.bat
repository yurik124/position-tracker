@echo off
rem Первичная установка и обновление зависимостей «Позиций».
rem Проверяет программы, ставит пакеты Python и фронтенда, собирает интерфейс,
rem применяет миграции БД. Можно запускать повторно — ничего не сломает.
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo [1/6] Проверка программ...
where uv >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Не найден uv. Установите: winget install --id astral-sh.uv -e
    echo          и откройте новое окно терминала.
    exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Не найден Node.js. Установите Node.js 24 или новее: winget install --id OpenJS.NodeJS.LTS -e
    exit /b 1
)
node -e "process.exit(Number(process.versions.node.split('.')[0]) >= 24 ? 0 : 1)"
if errorlevel 1 (
    echo [ОШИБКА] Нужен Node.js 24 или новее, сейчас:
    node --version
    exit /b 1
)
where pnpm >nul 2>nul
if errorlevel 1 (
    echo [ОШИБКА] Не найден pnpm. Установите: npm install -g pnpm
    exit /b 1
)

echo [2/6] Файл настроек .env...
if not exist ".env" (
    copy /y ".env.example" ".env" >nul
    echo        Создан .env из .env.example
) else (
    echo        .env уже есть — не трогаю
)

echo [3/6] Пакеты Python (uv sync)...
uv sync
if errorlevel 1 goto :fail

echo [4/6] Пакеты фронтенда (pnpm install)...
call pnpm --dir frontend install
if errorlevel 1 goto :fail

echo [5/6] Сборка интерфейса (pnpm build)...
call pnpm --dir frontend build
if errorlevel 1 goto :fail

echo [6/6] Миграции базы данных...
uv run position-tracker migrate
if errorlevel 1 goto :fail

echo.
echo Готово. Запуск программы: run.bat
exit /b 0

:fail
echo.
echo [ОШИБКА] Установка не завершена — см. сообщения выше.
exit /b 1
