"""File metadata and upload schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ListResponse, ORMModel, UTCDateTime

FileKind = Literal["image", "video", "document", "archive", "other"]
FileScope = Literal["private", "shared"]


class FileResponse(ORMModel):
    id: str
    original_filename: str
    mime_type: str
    size_bytes: int
    folder_id: str | None = None
    owner_id: str
    scope: FileScope
    created_at: UTCDateTime
    updated_at: UTCDateTime
    kind: FileKind


FileListResponse = ListResponse[FileResponse]


class UploadFailure(BaseModel):
    filename: str
    error: str


class UploadResponse(BaseModel):
    files: list[FileResponse]
    failed: list[UploadFailure]


class FileUpdateRequest(BaseModel):
    original_filename: str | None = Field(default=None, min_length=1, max_length=1024)
    folder_id: str | None = None

    @model_validator(mode="after")
    def _has_changes(self) -> "FileUpdateRequest":
        if not self.model_fields_set:
            raise ValueError("Provide at least one field to update")
        return self


class MoveFileRequest(BaseModel):
    folder_id: str | None = None
