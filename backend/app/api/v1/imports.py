"""Маршруты импорта запросов из файла CSV или XLSX."""

from fastapi import APIRouter, UploadFile

from app.api.deps import ImportStoreDep, SessionDep
from app.core.constants import IMPORT_MAX_FILE_BYTES
from app.core.exceptions import AppError
from app.schemas.imports import ImportIn, ImportPreview, ImportResult
from app.services import query_import as import_service

router = APIRouter(prefix="/projects/{project_id}/import", tags=["Запросы"])

_FILE_TOO_LARGE = 413
_BYTES_IN_MB = 1024 * 1024


@router.post("/preview", summary="Загрузить файл и показать предпросмотр")
async def preview(
    session: SessionDep, store: ImportStoreDep, project_id: int, file: UploadFile
) -> ImportPreview:
    """Разбирает CSV или XLSX: первые строки, колонки, предложенное сопоставление."""
    content = await file.read(IMPORT_MAX_FILE_BYTES + 1)
    if len(content) > IMPORT_MAX_FILE_BYTES:
        limit = IMPORT_MAX_FILE_BYTES // _BYTES_IN_MB
        raise AppError(f"Файл больше {limit} МБ — разбейте его на части", _FILE_TOO_LARGE)
    return await import_service.preview(
        session, store, project_id, file.filename or "файл", content
    )


@router.post("", summary="Импортировать запросы из загруженного файла")
async def import_queries(
    session: SessionDep, store: ImportStoreDep, project_id: int, payload: ImportIn
) -> ImportResult:
    """Добавляет запросы по выбранному сопоставлению колонок."""
    return await import_service.import_queries(session, store, project_id, payload)
