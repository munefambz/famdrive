"""Reusable FastAPI dependency aliases."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.security import CurrentUser
from app.db.base import get_db
from app.storage import StorageBackend
from app.storage.factory import get_storage_backend

DbDep = Annotated[Session, Depends(get_db)]


def get_storage() -> StorageBackend:
    return get_storage_backend()


StorageDep = Annotated[StorageBackend, Depends(get_storage)]

__all__ = ["CurrentUser", "DbDep", "StorageDep", "get_storage"]
