"""Personal activity feed."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from app.api.deps import CurrentUser, DbDep
from app.models.storage import ActivityLog
from app.schemas.activity import ActivityItem, ActivityListResponse

router = APIRouter(prefix="/api/activity", tags=["activity"])


@router.get("", response_model=ActivityListResponse)
def list_activity(
    user: CurrentUser,
    db: DbDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=200)] = 20,
) -> ActivityListResponse:
    filters = {"actor_id": user.id}
    all_entries = db.query(
        ActivityLog,
        filters,
        order_by=(("created_at", True), ("id", False)),
    )
    total = len(all_entries)
    start = (page - 1) * page_size
    entries = all_entries[start : start + page_size]
    return ActivityListResponse(
        items=[ActivityItem.model_validate(entry) for entry in entries],
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )
