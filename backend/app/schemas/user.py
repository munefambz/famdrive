"""User-facing identity schema (never includes password_hash)."""

from __future__ import annotations

from typing import Literal

from pydantic import EmailStr, Field

from app.schemas.common import ORMModel, UTCDateTime


class UserResponse(ORMModel):
    id: str
    full_name: str
    email: EmailStr
    role: Literal["admin", "member"]
    status: Literal["pending", "active", "suspended"]
    avatar_url: str | None = None
    created_at: UTCDateTime
    storage_used_bytes: int = Field(default=0, ge=0)
    storage_limit_bytes: int = Field(default=5 * 1024**3, ge=0)
