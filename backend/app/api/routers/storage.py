"""Storage usage endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbDep
from app.schemas.storage import StorageUsageResponse
from app.services.usage import storage_usage

router = APIRouter(prefix="/api/storage", tags=["storage"])


@router.get("/usage", response_model=StorageUsageResponse)
def get_usage(user: CurrentUser, db: DbDep) -> StorageUsageResponse:
    return storage_usage(db, user)
