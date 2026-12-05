"""Configurable storage backends with strict, UUID-only object keys."""

from app.storage.base import (
    CHUNK_SIZE,
    PRIVATE_CATEGORIES,
    SHARED_CATEGORIES,
    StorageBackend,
    StorageError,
    safe_key,
    validate_key,
)
from app.storage.factory import get_storage_backend
from app.storage.ftp import FTPSStorageBackend, FTPStorageBackend
from app.storage.http import HttpStorageBackend
from app.storage.local import LocalStorageBackend
from app.storage.sftp import SFTPStorageBackend

__all__ = [
    "CHUNK_SIZE",
    "PRIVATE_CATEGORIES",
    "SHARED_CATEGORIES",
    "FTPSStorageBackend",
    "FTPStorageBackend",
    "HttpStorageBackend",
    "LocalStorageBackend",
    "SFTPStorageBackend",
    "StorageBackend",
    "StorageError",
    "get_storage_backend",
    "safe_key",
    "validate_key",
]
