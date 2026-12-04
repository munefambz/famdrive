"""File endpoints (list, streaming upload/download/preview, metadata, delete)."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import quote

from fastapi import APIRouter, File, Form, Query, Response, UploadFile, status
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbDep, StorageDep
from app.schemas.file import (
    FileListResponse,
    FileResponse,
    FileScope,
    FileUpdateRequest,
    MoveFileRequest,
    UploadResponse,
)
from app.schemas.file import FileKind
from app.services import files as file_service
from app.services import permissions
from app.storage import CHUNK_SIZE

router = APIRouter(prefix="/api/files", tags=["files"])


def _content_disposition(filename: str, disposition: str) -> str:
    ascii_name = filename.encode("ascii", "ignore").decode("ascii").replace('"', "") or "download"
    encoded = quote(filename, safe="")
    return f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{encoded}'


def _stream(storage, key: str):
    with storage.open(key) as handle:
        while chunk := handle.read(CHUNK_SIZE):
            yield chunk


@router.get("", response_model=FileListResponse)
def list_files(
    user: CurrentUser,
    db: DbDep,
    scope: Annotated[FileScope, Query()] = "private",
    folder_id: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
    sort: Annotated[str, Query(pattern="^(name|created_at|size|mime_type)$")] = "created_at",
    order: Annotated[str, Query(pattern="^(asc|desc)$")] = "desc",
    search: Annotated[str | None, Query(max_length=200)] = None,
    kind: Annotated[FileKind | None, Query()] = None,
) -> FileListResponse:
    files, total = file_service.list_files(
        db,
        user,
        scope=scope,
        folder_id=folder_id,
        page=page,
        page_size=page_size,
        sort=sort,
        order=order,
        search=search,
        kind=kind,
    )
    return FileListResponse(
        items=[FileResponse.model_validate(item) for item in files],
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )


@router.post(
    "/upload",
    response_model=UploadResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_files(
    user: CurrentUser,
    db: DbDep,
    storage: StorageDep,
    files: Annotated[list[UploadFile], File(...)],
    scope: Annotated[FileScope, Form()] = "private",
    folder_id: Annotated[str | None, Form()] = None,
) -> UploadResponse:
    succeeded, failed = file_service.upload_files(db, storage, user, files, scope, folder_id)
    return UploadResponse(files=succeeded, failed=failed)


@router.get("/{file_id}", response_model=FileResponse)
def get_file(file_id: str, user: CurrentUser, db: DbDep) -> FileResponse:
    file = permissions.get_accessible_file(db, file_id, user)
    return FileResponse.model_validate(file)


@router.get("/{file_id}/download")
def download_file(file_id: str, user: CurrentUser, db: DbDep, storage: StorageDep) -> StreamingResponse:
    file = permissions.get_accessible_file(db, file_id, user)
    return StreamingResponse(
        _stream(storage, file.storage_key),
        media_type=file.mime_type,
        headers={
            "Content-Disposition": _content_disposition(file.original_filename, "attachment"),
            "Content-Length": str(file.size_bytes),
        },
    )


@router.get("/{file_id}/preview")
def preview_file(file_id: str, user: CurrentUser, db: DbDep, storage: StorageDep) -> StreamingResponse:
    file = permissions.get_accessible_file(db, file_id, user)
    return StreamingResponse(
        _stream(storage, file.storage_key),
        media_type=file.mime_type,
        headers={
            "Content-Disposition": _content_disposition(file.original_filename, "inline"),
            "Content-Length": str(file.size_bytes),
        },
    )


@router.patch("/{file_id}", response_model=FileResponse)
def update_file(
    file_id: str,
    payload: FileUpdateRequest,
    user: CurrentUser,
    db: DbDep,
) -> FileResponse:
    file = permissions.get_accessible_file(db, file_id, user)
    if "folder_id" in payload.model_fields_set:
        file = file_service.move_file(db, user, file_id, payload.folder_id)
    if payload.original_filename is not None:
        file = file_service.rename_file(db, user, file_id, payload.original_filename)
    return FileResponse.model_validate(file)


@router.post("/{file_id}/move", response_model=FileResponse)
def move_file(
    file_id: str,
    payload: MoveFileRequest,
    user: CurrentUser,
    db: DbDep,
) -> FileResponse:
    return FileResponse.model_validate(file_service.move_file(db, user, file_id, payload.folder_id))


@router.delete("/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_file(file_id: str, user: CurrentUser, db: DbDep, storage: StorageDep) -> Response:
    file_service.delete_file(db, storage, user, file_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
