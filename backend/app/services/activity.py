"""Activity logging."""

from __future__ import annotations

from app.db.firestore import FirestoreStore
from app.models.storage import ActivityLog


def log_activity(
    db: FirestoreStore,
    *,
    actor_id: str,
    action: str,
    target_type: str,
    target_name: str,
    target_id: str | None = None,
) -> ActivityLog:
    entry = ActivityLog(
        actor_id=actor_id,
        action=action,
        target_type=target_type,
        target_name=target_name[:512],
        target_id=target_id,
    )
    db.add(entry)
    db.flush()
    return entry
