"""Folder endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.deps import CurrentUser, DbDep, StorageDep
from app.schemas.file import FileScope
from app.schemas.folder import (
    FolderCreateRequest,
    FolderListResponse,
    FolderResponse,
    FolderUpdateRequest,
)
from app.services import folders as folder_service
from app.services import permissions

router = APIRouter(prefix="/api/folders", tags=["folders"])


@router.get("", response_model=FolderListResponse)
def list_folders(
    user: CurrentUser,
    db: DbDep,
    scope: Annotated[FileScope, Query()] = "private",
    folder_id: Annotated[str | None, Query()] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> FolderListResponse:
    folders, total = folder_service.list_folders(
        db, user, scope=scope, folder_id=folder_id, page=page, page_size=page_size
    )
    return FolderListResponse(
        items=[folder_service.folder_to_response(db, folder) for folder in folders],
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )


@router.post("", response_model=FolderResponse, status_code=status.HTTP_201_CREATED)
def create_folder(payload: FolderCreateRequest, user: CurrentUser, db: DbDep) -> FolderResponse:
    folder = folder_service.create_folder(
        db,
        user,
        name=payload.name,
        parent_id=payload.parent_id,
        scope=payload.scope,
    )
    return folder_service.folder_to_response(db, folder)


@router.get("/{folder_id}", response_model=FolderResponse)
def get_folder(folder_id: str, user: CurrentUser, db: DbDep) -> FolderResponse:
    folder = permissions.get_accessible_folder(db, folder_id, user)
    return folder_service.folder_to_response(db, folder)


@router.patch("/{folder_id}", response_model=FolderResponse)
def update_folder(
    folder_id: str,
    payload: FolderUpdateRequest,
    user: CurrentUser,
    db: DbDep,
) -> FolderResponse:
    current = permissions.get_accessible_folder(db, folder_id, user)
    parent_id = (
        payload.parent_id
        if "parent_id" in payload.model_fields_set
        else current.parent_id
    )
    folder = folder_service.update_folder(
        db,
        user,
        folder_id,
        name=payload.name,
        parent_id=parent_id,
    )
    return folder_service.folder_to_response(db, folder)


@router.delete("/{folder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_folder(
    folder_id: str,
    user: CurrentUser,
    db: DbDep,
    storage: StorageDep,
) -> Response:
    folder_service.delete_folder(db, storage, user, folder_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
