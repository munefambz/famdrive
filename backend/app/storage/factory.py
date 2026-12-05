"""Storage backend factory."""

from __future__ import annotations

from functools import lru_cache

from app.config import settings
from app.storage.base import StorageBackend
from app.storage.ftp import FTPStorageBackend, FTPSStorageBackend
from app.storage.http import HttpStorageBackend
from app.storage.local import LocalStorageBackend
from app.storage.sftp import SFTPStorageBackend


@lru_cache(maxsize=1)
def get_storage_backend() -> StorageBackend:
    """Instantiate the configured backend once per process."""
    backend = settings.STORAGE_BACKEND
    if backend == "local":
        return LocalStorageBackend()
    if backend == "sftp":
        return SFTPStorageBackend()
    if backend == "ftps":
        return FTPSStorageBackend()
    if backend == "ftp":
        return FTPStorageBackend()
    if backend == "http":
        return HttpStorageBackend()
    raise ValueError(f"Unsupported storage backend: {backend}")
