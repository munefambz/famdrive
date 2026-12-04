"""Folder schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ListResponse, ORMModel, UTCDateTime
from app.schemas.file import FileScope


class Breadcrumb(BaseModel):
    id: str
    name: str


class FolderResponse(ORMModel):
    id: str
    name: str
    parent_id: str | None = None
    owner_id: str
    scope: FileScope
    created_at: UTCDateTime
    updated_at: UTCDateTime
    breadcrumbs: list[Breadcrumb] = Field(default_factory=list)


FolderListResponse = ListResponse[FolderResponse]


class FolderCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    parent_id: str | None = None
    scope: FileScope = "private"


class FolderUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    parent_id: str | None = None

    @model_validator(mode="after")
    def _has_changes(self) -> "FolderUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self
