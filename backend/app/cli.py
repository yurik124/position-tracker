"""Команда ``position-tracker``: миграции и запуск сервера.

uv run position-tracker                 — миграции БД, затем сервер
uv run position-tracker serve           — то же самое
uv run position-tracker serve --open    — и открыть интерфейс в браузере
uv run position-tracker migrate         — только миграции БД
uv run position-tracker openapi         — сохранить схему OpenAPI (для типов фронтенда)
"""

import argparse
import json
import logging
import threading
import webbrowser
from pathlib import Path

import uvicorn

from app.core.config import ROOT_DIR, Settings, get_settings
from app.core.constants import BROWSER_OPEN_DELAY_SECONDS, OPENAPI_SCHEMA_FILE_NAME
from app.core.logging import setup_logging
from app.db.migrate import upgrade_database
from app.main import create_app

logger = logging.getLogger(__name__)


def _open_browser_later(url: str) -> None:
    """Открывает интерфейс в браузере, когда сервер успеет запуститься."""
    timer = threading.Timer(BROWSER_OPEN_DELAY_SECONDS, webbrowser.open, args=[url])
    timer.daemon = True
    timer.start()


def _serve(settings: Settings, *, open_browser: bool) -> None:
    """Применяет миграции и запускает сервер.

    Цикл событий — стандартный asyncio (на Windows это Proactor), без uvloop.
    Автоперезагрузку не включаем: на Windows она переключает цикл на Selector.

    Args:
        settings: Настройки приложения.
        open_browser: Открыть ли интерфейс в браузере после запуска.
    """
    upgrade_database(settings)
    if open_browser:
        _open_browser_later(f"http://{settings.host}:{settings.port}")
    uvicorn.run(
        create_app(settings),
        host=settings.host,
        port=settings.port,
        loop="asyncio",
        log_config=None,
    )


def export_openapi(settings: Settings, output: Path) -> None:
    """Сохраняет схему OpenAPI в файл — из неё генерируются типы фронтенда.

    Сервер и БД не запускаются: схема строится по маршрутам приложения.
    Ключи сортируются, чтобы файл не менялся без изменений API.

    Args:
        settings: Настройки приложения.
        output: Куда записать схему (JSON, UTF-8).
    """
    schema = create_app(settings).openapi()
    output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(schema, ensure_ascii=False, indent=2, sort_keys=True)
    output.write_text(text + "\n", encoding="utf-8")
    logger.info("Схема OpenAPI сохранена: %s", output)


def main(argv: list[str] | None = None) -> None:
    """Разбирает аргументы командной строки и выполняет команду.

    Args:
        argv: Аргументы (по умолчанию — из командной строки).
    """
    parser = argparse.ArgumentParser(prog="position-tracker", description="Позиции")
    parser.add_argument(
        "command",
        nargs="?",
        default="serve",
        choices=["serve", "migrate", "openapi"],
        help=(
            "serve — миграции и сервер (по умолчанию), migrate — только миграции, "
            "openapi — сохранить схему API"
        ),
    )
    parser.add_argument(
        "--open",
        action="store_true",
        dest="open_browser",
        help="открыть интерфейс в браузере после запуска сервера",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT_DIR / OPENAPI_SCHEMA_FILE_NAME,
        help="куда сохранить схему для команды openapi",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging(settings)

    if args.command == "migrate":
        upgrade_database(settings)
    elif args.command == "openapi":
        export_openapi(settings, args.output)
    else:
        _serve(settings, open_browser=args.open_browser)


if __name__ == "__main__":
    main()
