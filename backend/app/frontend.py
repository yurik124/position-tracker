"""Раздача собранного фронтенда (одностраничное приложение React).

Файлы из ``frontend/dist`` отдаются как есть; любой другой адрес вне ``/api``
получает ``index.html`` — маршрутизацией занимается React Router.
"""

import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import FileResponse, JSONResponse

from app.core.constants import API_V1_PREFIX, FRONTEND_INDEX_FILE

logger = logging.getLogger(__name__)

_NOT_BUILT_MESSAGE = (
    "Интерфейс не собран. Выполните setup.bat (или pnpm build в папке frontend) "
    "и перезапустите программу. API работает: /api/v1/docs"
)


def mount_frontend(app: FastAPI, dist_dir: Path) -> None:
    """Подключает раздачу фронтенда к приложению.

    Маршрут регистрируется последним и не перехватывает ``/api``.
    Если фронтенд не собран, на любой адрес отвечает подсказкой.

    Args:
        app: Приложение FastAPI (маршруты API уже подключены).
        dist_dir: Папка собранного фронтенда.
    """
    root = dist_dir.resolve()
    index_file = root / FRONTEND_INDEX_FILE
    api_prefix = API_V1_PREFIX.strip("/").split("/")[0] + "/"

    if not index_file.is_file():
        logger.warning("Фронтенд не найден: %s", index_file)

    @app.get("/{path:path}", include_in_schema=False, response_model=None)
    async def serve_frontend(path: str) -> FileResponse | JSONResponse:
        """Отдаёт файл фронтенда или ``index.html``."""
        if path.startswith(api_prefix):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Не найдено")
        if not index_file.is_file():
            return JSONResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content={"detail": _NOT_BUILT_MESSAGE},
            )
        candidate = (root / path).resolve()
        # Защита от выхода за пределы папки (../).
        if path and candidate.is_relative_to(root) and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index_file)
