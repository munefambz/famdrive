"""File listing, upload, metadata and deletion services."""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import BinaryIO

from fastapi import HTTPException, UploadFile, status

from app.config import settings
from app.core.errors import flatten_detail
from app.db.base import utcnow
from app.db.firestore import FirestoreStore
from app.models.storage import File, UploadSession
from app.models.user import User
from app.schemas.file import FileResponse, UploadFailure
from app.services import permissions
from app.services.activity import log_activity
from app.storage import CHUNK_SIZE, StorageBackend, StorageError, safe_key

logger = logging.getLogger(__name__)

DOCUMENT_MIMES = {
    "application/pdf",
    "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.ms-excel",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-powerpoint",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
    "text/csv",
    "text/markdown",
}
ARCHIVE_MIMES = {
    "application/zip",
    "application/x-zip-compressed",
    "application/x-tar",
    "application/gzip",
    "application/x-7z-compressed",
    "application/vnd.rar",
    "application/x-rar-compressed",
}
ARCHIVE_SUFFIXES = {".zip", ".tar", ".gz", ".tgz", ".rar", ".7z", ".bz2"}
DOCUMENT_SUFFIXES = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv"}


class FileTooLargeError(Exception):
    """Raised when an upload exceeds the configured limit."""


def kind_from_mime(mime_type: str, filename: str = "") -> str:
    mime = (mime_type or "").lower().split(";", 1)[0].strip()
    suffix = Path(filename).suffix.lower()
    if mime.startswith("image/"):
        return "image"
    if mime.startswith("video/"):
        return "video"
    if mime in DOCUMENT_MIMES or suffix in DOCUMENT_SUFFIXES or mime.startswith("text/"):
        return "document"
    if mime in ARCHIVE_MIMES or suffix in ARCHIVE_SUFFIXES:
        return "archive"
    return "other"


def display_filename(filename: str | None) -> str:
    """Strip client-supplied directories and control characters from names."""
    raw = filename or "file"
    raw = raw.replace("\\", "/").rsplit("/", 1)[-1]
    raw = re.sub(r"[\x00-\x1f\x7f]", "", raw).strip()
    return (raw or "file")[:512]


class MonitoredStream:
    """Chunk reader enforcing a byte cap while computing a SHA-256 checksum."""

    def __init__(self, stream: BinaryIO, max_bytes: int) -> None:
        self.stream = stream
        self.max_bytes = max_bytes
        self.hasher = hashlib.sha256()
        self.bytes_read = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self.stream.read(size if size > 0 else CHUNK_SIZE)
        if not chunk:
            return b""
        self.bytes_read += len(chunk)
        if self.bytes_read > self.max_bytes:
            raise FileTooLargeError(
                f"File exceeds the maximum upload size of {settings.MAX_UPLOAD_SIZE_MB} MB"
            )
        self.hasher.update(chunk)
        return chunk

    @property
    def checksum(self) -> str:
        return self.hasher.hexdigest()


def list_files(
    db: FirestoreStore,
    user: User,
    *,
    scope: str,
    folder_id: str | None,
    page: int,
    page_size: int,
    sort: str,
    order: str,
    search: str | None,
    kind: str | None,
) -> tuple[list[File], int]:
    permissions.require_scope(db, user, scope)
    if folder_id:
        permissions.check_folder_for_write(db, user, folder_id, scope)

    filters: dict[str, object] = (
        {"owner_id": user.id, "scope": scope, "deleted_at": None}
        if scope == "private"
        else {"scope": scope, "deleted_at": None}
    )
    if folder_id:
        filters["folder_id"] = folder_id
    else:
        filters["folder_id"] = None
    if kind:
        filters["kind"] = kind

    sort_fields = {
        "name": "original_filename",
        "created_at": "created_at",
        "size": "size_bytes",
        "mime_type": "mime_type",
    }
    descending = order == "desc"
    files = db.query(
        File,
        filters,
        order_by=((sort_fields[sort], descending), ("id", False)),
    )
    if search:
        normalized_search = search.casefold()
        files = [
            file
            for file in files
            if normalized_search in file.original_filename.casefold()
        ]
    total = len(files)
    start = (page - 1) * page_size
    return files[start : start + page_size], total


def upload_files(
    db: FirestoreStore,
    storage: StorageBackend,
    user: User,
    uploads: list[UploadFile],
    scope: str,
    folder_id: str | None,
) -> tuple[list[FileResponse], list[UploadFailure]]:
    permissions.require_scope(db, user, scope)
    permissions.check_folder_for_write(db, user, folder_id, scope)

    succeeded: list[FileResponse] = []
    failed: list[UploadFailure] = []

    for upload in uploads:
        name = display_filename(upload.filename)
        session = UploadSession(
            owner_id=user.id,
            scope=scope,
            folder_id=folder_id,
            original_filename=name,
            status="started",
            expected_size=upload.size,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        key: str | None = None
        uploaded_to_storage = False
        monitored: MonitoredStream | None = None
        try:
            if upload.size is not None and upload.size > settings.max_upload_size_bytes:
                raise FileTooLargeError(
                    f"File exceeds the maximum upload size of {settings.MAX_UPLOAD_SIZE_MB} MB"
                )
            mime = (upload.content_type or "application/octet-stream").lower().split(";", 1)[0].strip()
            kind = kind_from_mime(mime, name)
            key = safe_key(scope, user.id, kind, name)

            upload.file.seek(0)
            monitored = MonitoredStream(upload.file, settings.max_upload_size_bytes)
            written = storage.put_stream(monitored, key, mime)
            uploaded_to_storage = True

            file = File(
                original_filename=name,
                storage_key=key,
                mime_type=mime,
                size_bytes=written,
                kind=kind,
                folder_id=folder_id,
                owner_id=user.id,
                scope=scope,
                checksum=monitored.checksum,
            )
            db.add(file)
            db.flush()

            session.status = "completed"
            session.bytes_uploaded = written
            session.storage_key = key
            session.file_id = file.id
            session.completed_at = utcnow()
            log_activity(
                db,
                actor_id=user.id,
                action="file.uploaded",
                target_type="file",
                target_name=name,
                target_id=file.id,
            )
            db.commit()
            db.refresh(file)
            succeeded.append(FileResponse.model_validate(file))
        except Exception as exc:
            logger.exception("Upload failed for %s (scope=%s)", name, scope)
            db.rollback()
            if key and uploaded_to_storage:
                try:
                    storage.delete(key)
                except Exception:
                    pass  # object may never have been created
            session = db.get(UploadSession, session.id)
            if session is not None:
                session.status = "failed"
                session.error = _safe_error(exc)
                session.bytes_uploaded = monitored.bytes_read if monitored is not None else 0
                db.commit()
            failed.append(UploadFailure(filename=name, error=_safe_error(exc)))
        finally:
            upload.file.close()

    return succeeded, failed


def _safe_error(exc: Exception) -> str:
    if isinstance(exc, (FileTooLargeError, StorageError)):
        return str(exc)
    if isinstance(exc, HTTPException):
        return flatten_detail(exc.detail)
    return "Upload failed"


def rename_file(
    db: FirestoreStore, user: User, file_id: str, new_name: str | None
) -> File:
    file = permissions.get_accessible_file(db, file_id, user)
    if new_name is not None:
        file.original_filename = display_filename(new_name)
        file.updated_at = utcnow()
        log_activity(
            db,
            actor_id=user.id,
            action="file.renamed",
            target_type="file",
            target_name=file.original_filename,
            target_id=file.id,
        )
    db.commit()
    db.refresh(file)
    return file


def move_file(
    db: FirestoreStore, user: User, file_id: str, folder_id: str | None
) -> File:
    file = permissions.get_accessible_file(db, file_id, user)
    permissions.check_folder_for_write(db, user, folder_id, file.scope)
    file.folder_id = folder_id
    file.updated_at = utcnow()
    log_activity(
        db,
        actor_id=user.id,
        action="file.moved",
        target_type="file",
        target_name=file.original_filename,
        target_id=file.id,
    )
    db.commit()
    db.refresh(file)
    return file


def delete_file(
    db: FirestoreStore, storage: StorageBackend, user: User, file_id: str
) -> None:
    file = permissions.get_accessible_file(db, file_id, user)
    key = file.storage_key
    name = file.original_filename
    db.delete(file)
    db.commit()
    try:
        storage.delete(key)
    except Exception:
        pass  # the row is gone; a missing object must not break the response
    log_activity(
        db,
        actor_id=user.id,
        action="file.deleted",
        target_type="file",
        target_name=name,
        target_id=file_id,
    )
    db.commit()
