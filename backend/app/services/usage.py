"""Storage accounting and user response enrichment."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.storage import File
from app.models.user import User
from app.schemas.storage import StorageBreakdown, StorageUsageResponse
from app.schemas.user import UserResponse

KINDS = ("image", "video", "document", "archive", "other")


def _totals(db: Session, user: User) -> tuple[int, int, dict[str, int]]:
    rows = db.execute(
        select(File.owner_id, File.scope, File.kind, func.coalesce(func.sum(File.size_bytes), 0))
        .where(File.deleted_at.is_(None))
        .group_by(File.owner_id, File.scope, File.kind)
    ).all()

    used = 0
    shared_used = 0
    breakdown = {kind: 0 for kind in KINDS}
    for owner_id, scope, kind, size in rows:
        size = int(size or 0)
        if owner_id == user.id:
            breakdown[kind] = breakdown.get(kind, 0) + size
            if scope == "private":
                used += size
        if scope == "shared":
            shared_used += size
    return used, shared_used, breakdown


def user_response(user: User, db: Session) -> UserResponse:
    """Build a User payload with live usage numbers, never password data."""
    used, _, _ = _totals(db, user)
    return UserResponse.model_validate(
        user,
        update={
            "storage_used_bytes": used,
            "storage_limit_bytes": user.storage_limit_bytes or settings.USER_STORAGE_LIMIT_BYTES,
        },
    )


def storage_usage(db: Session, user: User) -> StorageUsageResponse:
    used, shared_used, breakdown = _totals(db, user)
    return StorageUsageResponse(
        used_bytes=used,
        limit_bytes=user.storage_limit_bytes or settings.USER_STORAGE_LIMIT_BYTES,
        shared_used_bytes=shared_used,
        shared_limit_bytes=settings.SHARED_STORAGE_LIMIT_BYTES,
        breakdown=StorageBreakdown(**{kind: breakdown.get(kind, 0) for kind in KINDS}),
    )
