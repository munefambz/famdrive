"""SFTP storage backend using paramiko with explicit timeouts."""

from __future__ import annotations

import logging
import posixpath
from collections.abc import Iterator
from contextlib import contextmanager
from typing import BinaryIO

import paramiko
from paramiko.sftp_client import SFTPClient

from app.config import settings
from app.storage.base import CHUNK_SIZE, StorageBackend, validate_key

logger = logging.getLogger(__name__)


class SFTPStorageBackend(StorageBackend):
    def __init__(self) -> None:
        self.host = settings.FTP_HOST
        self.port = settings.SFTP_PORT
        self.username = settings.FTP_USERNAME
        self.password = settings.FTP_PASSWORD
        self.root = settings.FTP_ROOT_DIRECTORY.rstrip("/") or "/"
        self.timeout = settings.SFTP_TIMEOUT_SECONDS

    @contextmanager
    def _connect(self) -> Iterator[SFTPClient]:
        client = paramiko.SSHClient()
        if settings.SFTP_AUTO_ADD_HOST_KEY:
            logger.warning(
                "SFTP_AUTO_ADD_HOST_KEY is enabled: host keys are not verified "
                "(man-in-the-middle risk). Disable it in production."
            )
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        else:
            client.load_system_host_keys()
            client.set_missing_host_key_policy(paramiko.RejectPolicy())
        try:
            client.connect(
                hostname=self.host,
                port=self.port,
                username=self.username,
                password=self.password,
                timeout=self.timeout,
                allow_agent=False,
                look_for_keys=False,
            )
            transport = client.get_transport()
            if transport is not None:
                transport.set_keepalive(30)
            sftp = client.open_sftp()
            try:
                yield sftp
            finally:
                sftp.close()
        finally:
            client.close()

    def _remote_path(self, key: str) -> str:
        validate_key(key)
        return posixpath.join(self.root, key)

    @staticmethod
    def _mkdir_p(sftp: SFTPClient, directory: str) -> None:
        if directory in {"", "/"}:
            return
        parts = [part for part in directory.split("/") if part]
        current = ""
        for part in parts:
            current = f"{current}/{part}"
            try:
                sftp.stat(current)
            except IOError:
                sftp.mkdir(current)

    @staticmethod
    def _write_all(remote, chunk: bytes) -> None:
        view = memoryview(chunk)
        while view:
            written = remote.write(view)
            if not written:
                raise OSError("SFTP write made no progress")
            view = view[written:]

    def put_stream(self, stream, key: str, content_type: str) -> int:
        remote_path = self._remote_path(key)
        written = 0
        with self._connect() as sftp:
            self._mkdir_p(sftp, posixpath.dirname(remote_path))
            with sftp.open(remote_path, "wb") as remote:
                while chunk := stream.read(CHUNK_SIZE):
                    self._write_all(remote, chunk)
                    written += len(chunk)
        return written

    @contextmanager
    def open(self, key: str) -> Iterator[BinaryIO]:
        remote_path = self._remote_path(key)
        with self._connect() as sftp:
            remote = sftp.open(remote_path, "rb")
            try:
                yield remote
            finally:
                remote.close()

    def delete(self, key: str) -> None:
        with self._connect() as sftp:
            try:
                sftp.remove(self._remote_path(key))
            except IOError:
                pass  # idempotent

    def exists(self, key: str) -> bool:
        with self._connect() as sftp:
            try:
                sftp.stat(self._remote_path(key))
                return True
            except IOError:
                return False

    def size(self, key: str) -> int:
        with self._connect() as sftp:
            try:
                return int(sftp.stat(self._remote_path(key)).st_size or 0)
            except IOError as exc:
                raise StorageError("Object not found") from exc

    def health(self) -> bool:
        try:
            with self._connect() as sftp:
                sftp.stat(self.root)
            return True
        except Exception:
            logger.warning("SFTP health check failed", exc_info=False)
            return False
