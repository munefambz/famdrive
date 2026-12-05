"""Storage accounting and user response enrichment."""

from __future__ import annotations

from app.config import settings
from app.db.firestore import FirestoreStore
from app.models.storage import File
from app.models.user import User
from app.schemas.storage import StorageBreakdown, StorageUsageResponse
from app.schemas.user import UserResponse

KINDS = ("image", "video", "document", "archive", "other")


def _totals(db: FirestoreStore, user: User) -> tuple[int, int, dict[str, int]]:
    owned_files = db.query(File, {"owner_id": user.id, "deleted_at": None})
    shared_files = db.query(File, {"scope": "shared", "deleted_at": None})
    files = {file.id: file for file in (*owned_files, *shared_files)}
    used = 0
    shared_used = 0
    breakdown = {kind: 0 for kind in KINDS}
    for file in files.values():
        size = int(file.size_bytes or 0)
        if file.owner_id == user.id:
            breakdown[file.kind] = breakdown.get(file.kind, 0) + size
            if file.scope == "private":
                used += size
        if file.scope == "shared":
            shared_used += size
    return used, shared_used, breakdown


_LEGACY_DEFAULT_LIMIT_BYTES = 5 * 1024**3


def _effective_limit(user: User) -> int:
    if settings.USER_STORAGE_LIMIT_BYTES <= 0 and user.storage_limit_bytes == _LEGACY_DEFAULT_LIMIT_BYTES:
        return 0
    if user.storage_limit_bytes == 0:
        return settings.USER_STORAGE_LIMIT_BYTES
    return user.storage_limit_bytes


def user_response(user: User, db: FirestoreStore) -> UserResponse:
    """Build a User payload with live usage numbers, never password data."""
    used, _, _ = _totals(db, user)
    return UserResponse.model_validate(user).model_copy(
        update={
            "storage_used_bytes": used,
            "storage_limit_bytes": _effective_limit(user),
        },
    )


def storage_usage(db: FirestoreStore, user: User) -> StorageUsageResponse:
    used, shared_used, breakdown = _totals(db, user)
    return StorageUsageResponse(
        used_bytes=used,
        limit_bytes=_effective_limit(user),
        shared_used_bytes=shared_used,
        shared_limit_bytes=settings.SHARED_STORAGE_LIMIT_BYTES,
        breakdown=StorageBreakdown(**{kind: breakdown.get(kind, 0) for kind in KINDS}),
    )
