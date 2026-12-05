"""FTP / explicit-TLS FTPS storage backends."""

from __future__ import annotations

import logging
import posixpath
from collections.abc import Iterator
from contextlib import contextmanager
from ftplib import FTP, FTP_TLS, all_errors
from typing import BinaryIO

from app.config import settings
from app.storage.base import CHUNK_SIZE, StorageBackend, StorageError, validate_key

logger = logging.getLogger(__name__)


class _CountingReader:
    """Wrap a stream that ftplib reads from, counting transferred bytes."""

    def __init__(self, stream: BinaryIO) -> None:
        self.stream = stream
        self.total = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self.stream.read(size)
        self.total += len(chunk)
        return chunk


class _FTPBase(StorageBackend):
    _tls = False

    def __init__(self) -> None:
        self.host = settings.FTP_HOST
        self.port = settings.FTP_PORT
        self.username = settings.FTP_USERNAME
        self.password = settings.FTP_PASSWORD
        self.root = settings.FTP_ROOT_DIRECTORY.rstrip("/") or "/"
        self.timeout = settings.FTP_TIMEOUT_SECONDS

    def _new_client(self):
        client: FTP = FTP_TLS() if self._tls else FTP()
        client.connect(self.host, self.port, timeout=min(self.timeout, 15))
        if client.sock is not None:
            client.sock.settimeout(self.timeout)
        if self._tls:
            client.auth()  # explicit TLS
        client.login(self.username, self.password)
        if self._tls:
            client.prot_p()  # encrypt the data channel too
        client.cwd(self.root)
        return client

    @contextmanager
    def _connect(self) -> Iterator[FTP]:
        client = self._new_client()
        try:
            yield client
        finally:
            try:
                client.quit()
            except all_errors:
                client.close()

    def _remote_path(self, key: str) -> str:
        return validate_key(key)

    @staticmethod
    def _mkdir_p(ftp: FTP, directory: str) -> None:
        origin = ftp.pwd()
        ftp.cwd(origin)
        for part in [item for item in directory.split("/") if item]:
            try:
                ftp.cwd(part)
            except all_errors:
                ftp.mkd(part)
                ftp.cwd(part)
        ftp.cwd(origin)

    def put_stream(self, stream: BinaryIO, key: str, content_type: str) -> int:
        remote = self._remote_path(key)
        reader = _CountingReader(stream)
        with self._connect() as ftp:
            self._mkdir_p(ftp, posixpath.dirname(remote))
            ftp.storbinary(f"STOR {remote}", reader, blocksize=CHUNK_SIZE)
        return reader.total

    @contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        remote = self._remote_path(key)
        with self._connect() as ftp:
            connection = ftp.transfercmd(f"RETR {remote}")
            handle = connection.makefile("rb")
            try:
                yield handle
            finally:
                handle.close()
                connection.close()
                ftp.voidresp()

    def delete(self, key: str) -> None:
        with self._connect() as ftp:
            try:
                ftp.delete(self._remote_path(key))
            except all_errors:
                pass  # idempotent

    def exists(self, key: str) -> bool:
        with self._connect() as ftp:
            try:
                return ftp.size(self._remote_path(key)) is not None
            except all_errors:
                return False

    def size(self, key: str) -> int:
        with self._connect() as ftp:
            try:
                value = ftp.size(self._remote_path(key))
            except all_errors as exc:
                raise StorageError("Object not found") from exc
            if value is None:
                raise StorageError("Object not found")
            return int(value)

    def health(self) -> bool:
        try:
            with self._connect() as ftp:
                ftp.pwd()
            return True
        except all_errors:
            logger.warning("%s health check failed", type(self).__name__)
            return False


class FTPSStorageBackend(_FTPBase):
    """FTP over explicit TLS (AUTH TLS + PROTECT PRIVATE)."""

    _tls = True


class FTPStorageBackend(_FTPBase):
    """Unencrypted FTP. Disabled unless explicitly opted into."""

    def __init__(self) -> None:
        if not settings.ALLOW_UNENCRYPTED_FTP:
            raise StorageError(
                "Unencrypted FTP is disabled. Set ALLOW_UNENCRYPTED_FTP=true to opt in."
            )
        logger.critical(
            "SECURITY WARNING: FamDrive is using unencrypted FTP. Credentials and "
            "file contents travel in clear text. Use SFTP or FTPS instead."
        )
        super().__init__()
