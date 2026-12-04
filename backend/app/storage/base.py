"""Storage backend contract, key allow-listing and key builder."""

from __future__ import annotations

import re
import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import contextmanager
from typing import BinaryIO

CHUNK_SIZE = 1024 * 1024  # 1 MiB streaming chunks

_UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_EXT_RE = re.compile(r"^[a-z0-9]{1,8}$")
_SAFE_KEY_RE = re.compile(
    r"^famdrive/"
    r"(?:users/[0-9a-f-]{36}/(?:Photos|Videos|Documents|Other)"
    r"|shared/(?:family_photos|family_documents|family_memories))"
    r"/[0-9a-f-]{36}\.[a-z0-9]{1,8}$"
)

PRIVATE_CATEGORIES = {
    "image": "Photos",
    "video": "Videos",
    "document": "Documents",
}
SHARED_CATEGORIES = {
    "image": "family_photos",
    "document": "family_documents",
}


class StorageError(RuntimeError):
    """Raised for invalid keys or storage backend failures."""


def validate_key(key: str) -> str:
    """Only allow the two documented FamDrive key shapes.

    This rejects ``..``, absolute paths, URL-encoded separators and any other
    client-influenced path before it reaches a filesystem or FTP server.
    """
    if not isinstance(key, str) or not _SAFE_KEY_RE.fullmatch(key):
        raise StorageError("Invalid storage key")
    return key


def safe_key(scope: str, user_id: str, kind: str, filename: str) -> str:
    """Build a new, UUID-only key inside the documented layout."""
    if scope not in {"private", "shared"}:
        raise StorageError("Invalid storage scope")
    if scope == "private" and not _UUID_RE.fullmatch(user_id):
        raise StorageError("Invalid owner id for storage key")

    suffix = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    extension = re.sub(r"[^a-z0-9]", "", suffix)[:8] or "bin"
    if not _EXT_RE.fullmatch(extension):
        raise StorageError("Invalid file extension")

    file_id = str(uuid.uuid4())
    if scope == "private":
        category = PRIVATE_CATEGORIES.get(kind, "Other")
        key = f"famdrive/users/{user_id}/{category}/{file_id}.{extension}"
    else:
        category = SHARED_CATEGORIES.get(kind, "family_memories")
        key = f"famdrive/shared/{category}/{file_id}.{extension}"
    return validate_key(key)


class StorageBackend(ABC):
    """Minimal async-or-sync interface implemented by every backend."""

    @abstractmethod
    def put_stream(self, stream: BinaryIO, key: str, content_type: str) -> int:
        """Stream ``stream`` to ``key``; return the number of bytes written."""

    @abstractmethod
    @contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        """Yield a readable binary file-like object for ``key``."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Delete ``key`` (missing keys are treated as already deleted)."""

    @abstractmethod
    def exists(self, key: str) -> bool:
        """Return whether ``key`` exists."""

    @abstractmethod
    def size(self, key: str) -> int:
        """Return object size in bytes."""

    @abstractmethod
    def health(self) -> bool:
        """Return True when the backend is reachable and usable."""
