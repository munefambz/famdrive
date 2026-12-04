"""Family membership and invitation schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.schemas.common import ORMModel, UTCDateTime
from app.schemas.file import FileResponse
from app.schemas.folder import FolderResponse
from app.schemas.user import UserResponse


class InvitationResponse(ORMModel):
    id: str
    email: EmailStr
    code: str
    role: Literal["admin", "member"]
    status: Literal["pending", "accepted", "expired"]
    created_at: UTCDateTime
    expires_at: UTCDateTime


class FamilyResponse(BaseModel):
    members: list[UserResponse]
    invitations: list[InvitationResponse]


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: Literal["member", "admin"] = "member"


class AcceptInvitationRequest(BaseModel):
    code: str = Field(min_length=1)


class FamilySummary(BaseModel):
    id: str = "primary"
    name: str = "Family"
    member_count: int = 0
    your_role: str = "member"
    your_status: str = "pending"


class AcceptInvitationResponse(BaseModel):
    message: str
    family: FamilySummary


class SharedRootResponse(BaseModel):
    folders: list[FolderResponse]
    files: list[FileResponse]
