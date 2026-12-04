"""Central authorization helpers.

Private resources are owner-only. Shared resources require an active family
membership. Family administration is restricted to admins.
"""

from __future__ import annotations

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.storage import File, Folder
from app.models.user import FamilyMembership, User


def require_admin(user: User) -> None:
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Administrator access required",
        )


def get_membership(db: Session, user_id: str) -> FamilyMembership | None:
    return db.scalar(
        select(FamilyMembership).where(
            FamilyMembership.user_id == user_id,
            FamilyMembership.family_id == "primary",
        )
    )


def require_shared_access(db: Session, user: User) -> None:
    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your family account is pending approval",
        )
    if user.role == "admin":
        return
    membership = get_membership(db, user.id)
    if membership is None or membership.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Active family membership is required for shared content",
        )


def require_scope(db: Session, user: User, scope: str) -> None:
    if scope == "private":
        return
    if scope == "shared":
        require_shared_access(db, user)
        return
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="scope must be private or shared",
    )


def _denied() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="You do not have permission to access this resource",
    )


def get_owned_file(db: Session, file_id: str, user: User) -> File:
    file = db.get(File, file_id)
    if file is None or file.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if file.owner_id != user.id:
        raise _denied()
    return file


def get_accessible_file(db: Session, file_id: str, user: User) -> File:
    file = db.get(File, file_id)
    if file is None or file.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if file.scope == "private":
        if file.owner_id != user.id:
            raise _denied()
    else:
        require_shared_access(db, user)
    return file


def get_owned_folder(db: Session, folder_id: str, user: User) -> Folder:
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Folder not found")
    if folder.owner_id != user.id:
        raise _denied()
    return folder


def get_accessible_folder(db: Session, folder_id: str, user: User) -> Folder:
    folder = db.get(Folder, folder_id)
    if folder is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Folder not found")
    if folder.scope == "private":
        if folder.owner_id != user.id:
            raise _denied()
    else:
        require_shared_access(db, user)
    return folder


def check_folder_for_write(db: Session, user: User, folder_id: str | None, scope: str) -> None:
    """Validate that a target folder exists, matches scope and is writable."""
    if folder_id is None:
        return
    folder = get_accessible_folder(db, folder_id, user)
    if folder.scope != scope:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Folder scope does not match the requested scope",
        )
