# Позиции

Локальная программа проверки позиций сайта в Яндексе и Google через API [jsonseo.ru](https://jsonseo.ru) с интерфейсом в браузере.

> Проект в разработке. Техническое задание и правила разработки — в [docs/INSTRUCTION.md](docs/INSTRUCTION.md), текущее состояние — в [docs/PROGRESS.md](docs/PROGRESS.md).

## Возможности (план)

- Позиции по поисковым системам, устройствам и регионам (регион и страна одновременно).
- История позиций, статистика по страницам, матрица «запрос → страница», каннибализация.
- ИИ-ответы, частотность (Частота / "Частота"), сезонность, реклама и колдунщики.
- Конкуренты, «кто вытеснил», упущенные и новые запросы, цели.
- Диагностика падений: сниппеты, аудит страниц, индекс «шторма», разрывы профилей.
- Оценка стоимости перед каждой проверкой, приоритеты запросов, контроль бюджета.
- Отчёты на почту, импорт из Яндекс Вебмастера и Google Search Console.
- MCP-сервер для Claude, резервные копии в облако.

## Установка (Windows)

Нужны программы (один раз):

| Программа | Установка | Проверка |
|---|---|---|
| Git | `winget install --id Git.Git -e` | `git --version` |
| uv (Python и пакеты) | `winget install --id astral-sh.uv -e` | `uv --version` |
| Node.js 24+ | `winget install --id OpenJS.NodeJS.LTS -e` | `node --version` |
| pnpm | `npm install -g pnpm` | `pnpm --version` |

Python отдельно ставить не нужно — uv скачает подходящую версию сам.
После установки программ откройте **новое** окно терминала.

```powershell
cd C:\Projects
git clone https://github.com/yurik124/position-tracker.git
cd position-tracker
.\setup.bat
```

`setup.bat` проверяет программы, создаёт `.env` из `.env.example`, ставит пакеты,
собирает интерфейс и создаёт базу данных. Его можно запускать повторно — например,
после `git pull`, если изменились зависимости.

## Запуск

```powershell
.\run.bat
```

Откроется браузер с интерфейсом: http://127.0.0.1:8080. Остановить — `Ctrl+C` в окне терминала.

Программа доступна только с этого компьютера (адрес 127.0.0.1).

## Где что лежит

| Что | Где |
|---|---|
| База данных | `data\positions.db` |
| Бэкапы БД перед миграцией | `data\backups\` (последние 10) |
| Логи | `logs\app.log` |
| Настройки запуска | `.env` (пример с пояснениями — `.env.example`) |

Папки `data`, `logs` и файл `.env` в git не попадают.

## Обновление

```powershell
git pull
.\setup.bat
```

## Разработка

| Команда | Что делает |
|---|---|
| `.\check.bat` | Все проверки: ruff, mypy, pytest, TypeScript, ESLint, Prettier, Vitest |
| `uv run position-tracker` | Сервер (с миграциями), без открытия браузера |
| `uv run position-tracker migrate` | Только миграции БД |
| `uv run alembic revision --autogenerate -m "описание"` | Новая миграция после изменения моделей |
| `pnpm --dir frontend gen:api` | Типы API для фронтенда из схемы OpenAPI бэкенда (`build` и `typecheck` делают это сами) |
| `pnpm --dir frontend dev` | Интерфейс с горячей перезагрузкой: http://127.0.0.1:5173 (сервер должен быть запущен) |
| `uv run pre-commit install` | Проверки ruff и mypy перед каждым коммитом |

На каждый push в `main` GitHub Actions запускает `setup.bat` и `check.bat` на Windows.

Для Linux/macOS и Docker — `Makefile` (`make setup`, `make run`, `make check`).

Документация API: http://127.0.0.1:8080/api/v1/docs
