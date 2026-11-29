"""Команда ``position-tracker``: миграции и запуск сервера.

uv run position-tracker                 — миграции БД, затем сервер
uv run position-tracker serve           — то же самое
uv run position-tracker serve --open    — и открыть интерфейс в браузере
uv run position-tracker migrate         — только миграции БД
"""

import argparse
import logging
import threading
import webbrowser

import uvicorn

from app.core.config import Settings, get_settings
from app.core.constants import BROWSER_OPEN_DELAY_SECONDS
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
        choices=["serve", "migrate"],
        help="serve — миграции и сервер (по умолчанию), migrate — только миграции",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        dest="open_browser",
        help="открыть интерфейс в браузере после запуска сервера",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    setup_logging(settings)

    if args.command == "migrate":
        upgrade_database(settings)
    else:
        _serve(settings, open_browser=args.open_browser)


if __name__ == "__main__":
    main()
