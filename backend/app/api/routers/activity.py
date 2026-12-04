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
    from sqlalchemy import func, select

    condition = ActivityLog.actor_id == user.id
    total = int(db.scalar(select(func.count(ActivityLog.id)).where(condition)) or 0)
    entries = list(
        db.scalars(
            select(ActivityLog)
            .where(condition)
            .order_by(ActivityLog.created_at.desc(), ActivityLog.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return ActivityListResponse(
        items=[ActivityItem.model_validate(entry) for entry in entries],
        total=total,
        page=page,
        page_size=page_size,
        has_more=page * page_size < total,
    )
