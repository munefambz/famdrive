"""Activity log schemas."""

from __future__ import annotations

from typing import Literal

from app.schemas.common import ListResponse, ORMModel, UTCDateTime


class ActivityItem(ORMModel):
    id: str
    action: str
    target_type: Literal["file", "folder", "user", "invitation", "account", "system"]
    target_name: str
    created_at: UTCDateTime


ActivityListResponse = ListResponse[ActivityItem]
