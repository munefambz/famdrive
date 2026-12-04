"""Local filesystem storage (development and tests)."""

from __future__ import annotations

import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from app.config import settings
from app.storage.base import CHUNK_SIZE, StorageBackend, StorageError, validate_key


class LocalStorageBackend(StorageBackend):
    def __init__(self, root_path: str | None = None) -> None:
        self.root = Path(root_path or settings.LOCAL_STORAGE_PATH).expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        validate_key(key)
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root):
            raise StorageError("Invalid storage key")
        return target

    def put_stream(self, stream: BinaryIO, key: str, content_type: str) -> int:
        target = self._path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        written = 0
        with target.open("wb") as destination:
            while chunk := stream.read(CHUNK_SIZE):
                destination.write(chunk)
                written += len(chunk)
        return written

    @contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        handle = self._path(key).open("rb")
        try:
            yield handle
        finally:
            handle.close()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def exists(self, key: str) -> bool:
        return self._path(key).is_file()

    def size(self, key: str) -> int:
        target = self._path(key)
        if not target.is_file():
            raise StorageError("Object not found")
        return target.stat().st_size

    def health(self) -> bool:
        try:
            self.root.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.root, delete=True) as probe:
                probe.write(b"ok")
                probe.flush()
            return True
        except OSError:
            return False
