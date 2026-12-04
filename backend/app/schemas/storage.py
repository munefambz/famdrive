"""Storage usage schema."""

from __future__ import annotations

from pydantic import BaseModel, Field


class StorageBreakdown(BaseModel):
    image: int = 0
    video: int = 0
    document: int = 0
    archive: int = 0
    other: int = 0


class StorageUsageResponse(BaseModel):
    used_bytes: int = Field(ge=0)
    limit_bytes: int = Field(ge=0)
    shared_used_bytes: int = Field(ge=0)
    shared_limit_bytes: int = Field(ge=0)
    breakdown: StorageBreakdown


class HealthResponse(BaseModel):
    status: str
    version: str
    checks: dict[str, str]
