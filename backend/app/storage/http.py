"""HTTPS storage bridge backend for cPanel/shared hosting behind FTP firewalls."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import BinaryIO

import httpx

from app.config import settings
from app.storage.base import CHUNK_SIZE, StorageBackend, StorageError, validate_key


class HttpStorageBackend(StorageBackend):
    """Stores and streams objects over HTTPS against a token-protected bridge."""

    def __init__(self) -> None:
        self.base_url = settings.HTTP_STORAGE_URL.strip()
        self.token = settings.HTTP_STORAGE_TOKEN.strip()
        self.timeout = httpx.Timeout(
            connect=15.0,
            read=float(settings.HTTP_STORAGE_TIMEOUT_SECONDS),
            write=float(settings.HTTP_STORAGE_TIMEOUT_SECONDS),
            pool=15.0,
        )
        if not self.base_url:
            raise StorageError("HTTP_STORAGE_URL must be configured for STORAGE_BACKEND=http")
        if not self.token:
            raise StorageError("HTTP_STORAGE_TOKEN must be configured for STORAGE_BACKEND=http")

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        headers = {
            "Authorization": f"Bearer {self.token}",
            "X-FamDrive-Token": self.token,
        }
        if extra:
            headers.update(extra)
        return headers

    def _params(self, key: str) -> dict[str, str]:
        return {"key": validate_key(key)}

    def put_stream(self, stream: BinaryIO, key: str, content_type: str) -> int:
        params = self._params(key)
        total = 0

        def _chunks() -> Iterator[bytes]:
            nonlocal total
            while True:
                chunk = stream.read(CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                yield chunk

        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.put(
                    self.base_url,
                    params=params,
                    headers=self._headers({"Content-Type": content_type or "application/octet-stream"}),
                    content=_chunks(),
                )
        except httpx.HTTPError as exc:
            raise StorageError(f"HTTP storage upload failed: {exc}") from exc

        if response.status_code not in (200, 201):
            raise StorageError(
                f"HTTP storage upload rejected ({response.status_code}): {response.text[:200]}"
            )
        return total

    @contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        params = self._params(key)
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                with client.stream(
                    "GET",
                    self.base_url,
                    params=params,
                    headers=self._headers(),
                ) as response:
                    if response.status_code == 404:
                        raise StorageError("Object not found")
                    if response.status_code != 200:
                        raise StorageError(
                            f"HTTP storage download failed ({response.status_code})"
                        )
                    yield _HttpxStreamReader(response)
        except StorageError:
            raise
        except httpx.HTTPError as exc:
            raise StorageError(f"HTTP storage download failed: {exc}") from exc

    def delete(self, key: str) -> None:
        params = self._params(key)
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                client.delete(self.base_url, params=params, headers=self._headers())
        except httpx.HTTPError:
            pass  # idempotent

    def exists(self, key: str) -> bool:
        params = self._params(key)
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.head(self.base_url, params=params, headers=self._headers())
                return response.status_code == 200
        except httpx.HTTPError:
            return False

    def size(self, key: str) -> int:
        params = self._params(key)
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.head(self.base_url, params=params, headers=self._headers())
        except httpx.HTTPError as exc:
            raise StorageError(f"HTTP storage stat failed: {exc}") from exc
        if response.status_code == 404:
            raise StorageError("Object not found")
        if response.status_code != 200:
            raise StorageError(f"HTTP storage stat failed ({response.status_code})")
        length = response.headers.get("Content-Length")
        if length is None:
            raise StorageError("HTTP storage stat missing Content-Length")
        return int(length)

    def health(self) -> None:
        try:
            with httpx.Client(timeout=self.timeout, follow_redirects=True) as client:
                response = client.get(
                    self.base_url,
                    params={"health": "1"},
                    headers=self._headers(),
                )
        except httpx.HTTPError as exc:
            raise StorageError(f"HTTP storage health check failed: {exc}") from exc
        if response.status_code != 200:
            raise StorageError(
                f"HTTP storage health check returned {response.status_code}"
            )


class _HttpxStreamReader:
    """Minimal BinaryIO-compatible adapter over an httpx streaming response."""

    def __init__(self, response: httpx.Response) -> None:
        self._iter = response.iter_bytes(chunk_size=CHUNK_SIZE)
        self._buffer = bytearray()

    def read(self, size: int = -1) -> bytes:
        if size is None or size < 0:
            chunks = [bytes(self._buffer)]
            self._buffer.clear()
            chunks.extend(self._iter)
            return b"".join(chunks)

        while len(self._buffer) < size:
            try:
                self._buffer.extend(next(self._iter))
            except StopIteration:
                break
        out = bytes(self._buffer[:size])
        del self._buffer[:size]
        return out
