"""Private FD-relative local originals. No client paths, symlinks or shared blobs."""

import codecs
import fcntl
import hashlib
import os
import re
import stat
import time
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from evidoc.documents.errors import DocumentFailure

CHUNK = 65536
KEY = re.compile(r"^[0-9a-f]{32}$")
DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC


def private_directory(path: Path) -> int:
    """Walk absolute components without following symlinks; never repair permissions."""
    path = path.absolute()
    fd = os.open("/", DIRECTORY_FLAGS)
    try:
        for part in path.parts[1:]:
            try:
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            except FileNotFoundError:
                os.mkdir(part, 0o700, dir_fd=fd)
                child = os.open(part, DIRECTORY_FLAGS, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            raise DocumentFailure(503)
        return fd
    except BaseException:
        os.close(fd)
        raise


def check_file(fd: int) -> os.stat_result:
    info = os.fstat(fd)
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o600
        or info.st_nlink != 1
    ):
        raise DocumentFailure(503)
    return info


@dataclass(frozen=True)
class StoredBytes:
    key: UUID
    size: int
    sha256: str


class TextUpload:
    def __init__(self, file: BinaryIO, key: UUID, limit: int, *, binary: bool = False) -> None:
        self.file, self.key, self.limit = file, key, limit
        self.size = 0
        self.digest = hashlib.sha256()
        self.decoder = codecs.getincrementaldecoder("utf-8")("strict")
        self.prefix = b""
        self.binary = binary

    def write(self, data: bytes) -> None:
        for offset in range(0, len(data), CHUNK):
            part = data[offset : offset + CHUNK]
            self.size += len(part)
            if self.size > self.limit:
                raise DocumentFailure(413)
            if not self.binary:
                try:
                    decoded = self.decoder.decode(part)
                except UnicodeError:
                    raise DocumentFailure(422) from None
                if any((ord(c) < 32 and c not in "\t\n\r") or ord(c) == 127 for c in decoded):
                    raise DocumentFailure(422)
                self.prefix = (self.prefix + part)[:16]
                if self.prefix.startswith(
                    (b"%PDF-", b"PK\x03\x04", b"\x89PNG", b"GIF87a", b"GIF89a")
                ):
                    raise DocumentFailure(415)
            self.digest.update(part)
            self.file.write(part)

    def finish(self) -> StoredBytes:
        try:
            if not self.binary:
                self.decoder.decode(b"", final=True)
        except UnicodeError:
            raise DocumentFailure(422) from None
        if self.size == 0:
            raise DocumentFailure(422)
        self.file.flush()
        os.fsync(self.file.fileno())
        return StoredBytes(self.key, self.size, self.digest.hexdigest())


class PrivateStorage:
    def __init__(self, root: Path, limit: int, budget: int, database: str = "isolated") -> None:
        self.limit, self.budget = limit, budget
        self.root = private_directory(root)
        self.directories: dict[str, int] = {}
        try:
            self.bind_database(database)
            for name in ("staging", "objects"):
                with suppress(FileExistsError):
                    os.mkdir(name, 0o700, dir_fd=self.root)
                fd = os.open(name, DIRECTORY_FLAGS, dir_fd=self.root)
                self.directories[name] = fd
                info = os.fstat(fd)
                if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
                    raise DocumentFailure(503)
        except BaseException:
            self.close()
            raise

    def bind_database(self, database: str) -> None:
        # Never reconcile one database against another database's storage root.
        if not re.fullmatch(r"(?:evidoc(?:_test_[0-9a-f]{12})?|isolated)", database):
            raise DocumentFailure(503)
        try:
            os.stat(".database", dir_fd=self.root, follow_symlinks=False)
        except FileNotFoundError:
            with os.scandir(self.root) as entries:
                if next(entries, None) is not None:
                    raise DocumentFailure(503) from None
        try:
            fd = os.open(
                ".database",
                os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                0o600,
                dir_fd=self.root,
            )
        except FileExistsError:
            fd = os.open(".database", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=self.root)
            try:
                check_file(fd)
                if os.read(fd, 100) != database.encode("ascii"):
                    raise DocumentFailure(503)
            finally:
                os.close(fd)
        else:
            try:
                os.write(fd, database.encode("ascii"))
                os.fsync(fd)
                os.fsync(self.root)
            finally:
                os.close(fd)

    def close(self) -> None:
        for fd in self.directories.values():
            os.close(fd)
        self.directories.clear()
        os.close(self.root)

    @contextmanager
    def locked(self) -> Iterator[None]:
        fd = os.open(
            ".lock",
            os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
            0o600,
            dir_fd=self.root,
        )
        try:
            check_file(fd)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise DocumentFailure(429) from None
            yield
        finally:
            os.close(fd)

    def names(self, area: str) -> list[str]:
        with os.scandir(self.directories[area]) as iterator:
            names: list[str] = []
            for entry in iterator:
                if len(names) >= 1024 or not KEY.fullmatch(entry.name):
                    raise DocumentFailure(503)
                names.append(entry.name)
            return sorted(names)

    def open(self, area: str, key: UUID) -> BinaryIO:
        fd = os.open(
            key.hex,
            os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK,
            dir_fd=self.directories[area],
        )
        try:
            check_file(fd)
            return os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise

    def usage(self) -> int:
        total = 0
        count = 0
        for area in self.directories:
            for name in self.names(area):
                with self.open(area, UUID(hex=name)) as handle:
                    total += os.fstat(handle.fileno()).st_size
                    count += 1
        if count >= 1000:
            raise DocumentFailure(429)
        return total

    @contextmanager
    def staging(self, *, binary: bool = False) -> Iterator[TextUpload]:
        # Reserve a whole file before accepting bytes; a single flock bounds total partials.
        if self.names("staging") or self.usage() + self.limit > self.budget:
            raise DocumentFailure(429)
        free = os.fstatvfs(self.root)
        if free.f_bavail * free.f_frsize < self.limit + 64 * 1024 * 1024:
            raise DocumentFailure(503)
        key = uuid4()
        fd = os.open(
            key.hex,
            os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW | os.O_CLOEXEC,
            0o600,
            dir_fd=self.directories["staging"],
        )
        try:
            with os.fdopen(fd, "w+b") as handle:
                yield TextUpload(handle, key, self.limit, binary=binary)
        finally:
            self.remove("staging", key)

    def promote(self, key: UUID) -> None:
        # All legitimate mutations hold the same root lock; UUID collision never overwrites.
        try:
            os.stat(key.hex, dir_fd=self.directories["objects"], follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise DocumentFailure(503)
        os.rename(
            key.hex,
            key.hex,
            src_dir_fd=self.directories["staging"],
            dst_dir_fd=self.directories["objects"],
        )
        os.fsync(self.directories["objects"])
        os.fsync(self.directories["staging"])

    def remove(self, area: str, key: UUID) -> None:
        try:
            # Reject substitutions; unlink only recognized original regular files.
            with self.open(area, key):
                pass
            os.unlink(key.hex, dir_fd=self.directories[area])
            os.fsync(self.directories[area])
        except FileNotFoundError:
            pass

    def older_than(self, area: str, key: UUID, seconds: int) -> bool:
        with self.open(area, key) as handle:
            return os.fstat(handle.fileno()).st_mtime < time.time() - seconds
