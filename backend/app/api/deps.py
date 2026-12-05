"""Reusable FastAPI dependency aliases."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends

from app.core.security import CurrentUser
from app.db.firestore import FirestoreStore, get_store
from app.storage import StorageBackend
from app.storage.factory import get_storage_backend

DbDep = Annotated[FirestoreStore, Depends(get_store)]


def get_storage() -> StorageBackend:
    return get_storage_backend()


StorageDep = Annotated[StorageBackend, Depends(get_storage)]

__all__ = ["CurrentUser", "DbDep", "StorageDep", "get_storage", "get_store"]
