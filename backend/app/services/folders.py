"""Folder CRUD, breadcrumbs and safe recursive deletion."""

from __future__ import annotations

import logging

from fastapi import HTTPException, status

from app.db.base import utcnow
from app.db.firestore import FirestoreStore
from app.models.storage import File, Folder
from app.models.user import User
from app.schemas.folder import Breadcrumb, FolderResponse
from app.services import permissions
from app.services.activity import log_activity
from app.storage import StorageBackend

logger = logging.getLogger(__name__)


def folder_to_response(db: FirestoreStore, folder: Folder) -> FolderResponse:
    breadcrumbs: list[Breadcrumb] = []
    current: Folder | None = folder
    visited: set[str] = set()
    while current is not None and current.id not in visited:
        visited.add(current.id)
        breadcrumbs.append(Breadcrumb(id=current.id, name=current.name))
        current = db.get(Folder, current.parent_id) if current.parent_id else None
    breadcrumbs.reverse()
    return FolderResponse.model_validate(folder).model_copy(
        update={"breadcrumbs": breadcrumbs}
    )


def list_folders(
    db: FirestoreStore,
    user: User,
    *,
    scope: str,
    folder_id: str | None,
    page: int,
    page_size: int,
) -> tuple[list[Folder], int]:
    permissions.require_scope(db, user, scope)
    if folder_id:
        permissions.check_folder_for_write(db, user, folder_id, scope)

    filters: dict[str, object] = (
        {"owner_id": user.id, "scope": scope}
        if scope == "private"
        else {"scope": scope}
    )
    if folder_id:
        filters["parent_id"] = folder_id
    else:
        filters["parent_id"] = None

    all_folders = db.query(
        Folder,
        filters,
        order_by=(("name", False), ("id", False)),
    )
    total = len(all_folders)
    start = (page - 1) * page_size
    return all_folders[start : start + page_size], total


def create_folder(
    db: FirestoreStore, user: User, *, name: str, parent_id: str | None, scope: str
) -> Folder:
    permissions.require_scope(db, user, scope)
    permissions.check_folder_for_write(db, user, parent_id, scope)
    folder = Folder(
        name=name.strip()[:255] or "Untitled folder",
        parent_id=parent_id,
        owner_id=user.id,
        scope=scope,
    )
    db.add(folder)
    log_activity(
        db,
        actor_id=user.id,
        action="folder.created",
        target_type="folder",
        target_name=folder.name,
        target_id=folder.id,
    )
    db.commit()
    db.refresh(folder)
    return folder


def update_folder(
    db: FirestoreStore,
    user: User,
    folder_id: str,
    *,
    name: str | None,
    parent_id: str | None,
) -> Folder:
    folder = permissions.get_accessible_folder(db, folder_id, user)

    if parent_id is not None:
        if parent_id == folder_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A folder cannot be moved into itself",
            )
        target = permissions.get_accessible_folder(db, parent_id, user)
        if target.scope != folder.scope:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Folder scope does not match the requested scope",
            )
        ancestor_id: str | None = target.parent_id
        visited: set[str] = set()
        while ancestor_id and ancestor_id not in visited:
            if ancestor_id == folder_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot move a folder into its own descendant",
                )
            visited.add(ancestor_id)
            ancestor = db.get(Folder, ancestor_id)
            ancestor_id = ancestor.parent_id if ancestor else None

        folder.parent_id = parent_id

    if name is not None:
        folder.name = name.strip()[:255] or folder.name
    folder.updated_at = utcnow()
    log_activity(
        db,
        actor_id=user.id,
        action="folder.updated",
        target_type="folder",
        target_name=folder.name,
        target_id=folder.id,
    )
    db.commit()
    db.refresh(folder)
    return folder


def _descendant_folder_ids(db: FirestoreStore, root_id: str) -> list[str]:
    ids: list[str] = [root_id]
    frontier: list[str] = [root_id]
    while frontier:
        children = [
            child.id
            for parent_id in frontier
            for child in db.query(Folder, {"parent_id": parent_id})
        ]
        new_children = [child for child in children if child not in ids]
        ids.extend(new_children)
        frontier = new_children
    return ids


def delete_folder(
    db: FirestoreStore, storage: StorageBackend, user: User, folder_id: str
) -> None:
    root = permissions.get_accessible_folder(db, folder_id, user)
    folder_ids = _descendant_folder_ids(db, folder_id)

    files_by_id = {
        file.id: file
        for folder_id in folder_ids
        for file in db.query(File, {"folder_id": folder_id, "deleted_at": None})
    }
    files = list(files_by_id.values())
    for file in files:
        try:
            storage.delete(file.storage_key)
        except Exception:
            logger.warning("Could not remove a storage object while deleting a folder")

    for file in files:
        db.delete(file)
    db.flush()

    # Delete children before parents to remain safe on databases that enforce
    # self-referential foreign keys immediately (MySQL in particular).
    for fid in reversed(folder_ids):
        folder = db.get(Folder, fid)
        if folder is not None:
            db.delete(folder)
    db.flush()

    log_activity(
        db,
        actor_id=user.id,
        action="folder.deleted",
        target_type="folder",
        target_name=root.name,
        target_id=folder_id,
    )
    db.commit()
