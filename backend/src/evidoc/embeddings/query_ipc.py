"""One bounded local query per private connection, serviced at worker batch boundaries."""

import hmac
import json
import math
import os
import re
import select
import socket
import stat
import struct
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from pathlib import Path
from time import monotonic
from uuid import uuid4

from evidoc.embeddings.inference import Inference, ModelError
from evidoc.embeddings.profile import DIMENSION
from evidoc.embeddings.query_protocol import valid_query

MAX_REQUEST = 4096
MAX_REPLY = 16384
QUERY_SECONDS = 6.5


class QueryError(Exception):
    pass


@dataclass(frozen=True)
class QueryVector:
    values: tuple[float, ...]
    wait_ms: float
    encode_ms: float
    exchange_ms: float


def address(database: str) -> Path:
    if not re.fullmatch(r"evidoc(?:_test_[0-9a-f]{12})?", database):
        raise QueryError("model_unavailable")
    return Path(".cache/query-ipc").absolute() / (database + ".sock")


def query_key() -> str:
    path = Path(".secrets/embedding_query_key")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as handle:
        info = os.fstat(handle.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise QueryError("model_unavailable")
        key = handle.read(66).removesuffix("\n")
    if re.fullmatch(r"[0-9a-f]{64}", key) is None:
        raise QueryError("model_unavailable")
    return key


def verify_peer(channel: socket.socket) -> None:
    _, uid, _ = struct.unpack("3i", channel.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
    if uid != os.getuid():
        raise QueryError("model_unavailable")


def remaining(deadline: float) -> float:
    left = deadline - monotonic()
    if left <= 0:
        raise QueryError("query_inference_deadline")
    return left


def packet(channel: socket.socket, maximum: int) -> dict[str, object]:
    raw, _, flags, _ = channel.recvmsg(maximum)
    if not raw or flags & (socket.MSG_TRUNC | socket.MSG_CTRUNC):
        raise QueryError("model_unavailable")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise QueryError("model_unavailable")
    return data


def send(channel: socket.socket, message: dict[str, object]) -> None:
    raw = json.dumps(message, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    if channel.send(raw) != len(raw):
        raise QueryError("model_unavailable")


def get_vector(
    database: str, query: str, deadline: float, check: Callable[[], None]
) -> QueryVector:
    if not valid_query(query):
        raise QueryError("invalid_query")
    identifier = uuid4().hex
    started = monotonic()
    try:
        path = address(database)
        for info, expected in ((path.parent.lstat(), stat.S_IFDIR), (path.lstat(), stat.S_IFSOCK)):
            if (
                stat.S_IFMT(info.st_mode) != expected
                or info.st_uid != os.getuid()
                or info.st_mode & 0o077
            ):
                raise QueryError("model_unavailable")
        key = query_key()
        with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
            client.settimeout(min(remaining(deadline), 0.15))
            client.connect(str(path))
            verify_peer(client)
            send(
                client,
                {
                    "id": identifier,
                    "key": key,
                    "query": query,
                    "deadline": deadline,
                    "started": started,
                },
            )
            while True:
                check()
                left = remaining(deadline)
                if select.select([client], [], [], min(left, 0.05))[0]:
                    response = packet(client, MAX_REPLY)
                    break
        remaining(deadline)
        if response.get("id") != identifier:
            raise QueryError("model_unavailable")
        error = response.get("error")
        if error in ("invalid_query", "query_inference_deadline", "model_unavailable"):
            raise QueryError(str(error))
        values = response.get("vector")
        wait, encode = response.get("wait_ms"), response.get("encode_ms")
        if (
            not isinstance(values, list)
            or len(values) != DIMENSION
            or any(type(x) not in (int, float) or not math.isfinite(x) for x in values)
            or not math.isclose(math.sqrt(sum(x * x for x in values)), 1, abs_tol=1e-5)
            or not isinstance(wait, (int, float))
            or not isinstance(encode, (int, float))
            or not 0 <= float(wait) <= QUERY_SECONDS * 1000
            or not 0 <= float(encode) <= QUERY_SECONDS * 1000
        ):
            raise QueryError("model_unavailable")
        return QueryVector(
            tuple(values), float(wait), float(encode), (monotonic() - started) * 1000
        )
    except TimeoutError:
        raise QueryError("query_inference_deadline") from None
    except (OSError, ValueError, RecursionError, OverflowError):
        raise QueryError("model_unavailable") from None


@dataclass(frozen=True)
class QueryServer:
    channel: socket.socket
    key: str

    def wait(self) -> None:
        select.select([self.channel], [], [], 0.5)

    def dispatch(self, model: Inference, check: Callable[[], None]) -> None:
        try:
            peer, _ = self.channel.accept()
        except BlockingIOError:
            return
        with peer:
            self._serve(peer, model, check)

    def _serve(self, peer: socket.socket, model: Inference, check: Callable[[], None]) -> None:
        try:
            verify_peer(peer)
            peer.settimeout(0.03)
            data = packet(peer, MAX_REQUEST)
            key, identifier, query = data.get("key"), data.get("id"), data.get("query")
            deadline, started = data.get("deadline"), data.get("started")
            now = monotonic()
            if (
                set(data) != {"key", "id", "query", "deadline", "started"}
                or not isinstance(key, str)
                or not key.isascii()
                or not hmac.compare_digest(key, self.key)
                or not isinstance(identifier, str)
                or re.fullmatch(r"[0-9a-f]{32}", identifier) is None
                or not isinstance(query, str)
                or not isinstance(deadline, (int, float))
                or not isinstance(started, (int, float))
                or not now - QUERY_SECONDS <= started <= now
                or not started < deadline <= started + QUERY_SECONDS
            ):
                return

            def available() -> None:
                check()
                remaining(deadline)
                # A second packet or EOF invalidates the one-request connection.
                if select.select([peer], [], [], 0)[0]:
                    raise QueryError("query_inference_deadline")

            result: dict[str, object] = {"id": identifier}
            try:
                if not valid_query(query):
                    raise QueryError("invalid_query")
                available()
                output = model.query(query, available, remaining(deadline))
                result.update(
                    vector=output.get("vector"),
                    encode_ms=output.get("encode_ms"),
                    wait_ms=(now - started) * 1000,
                )
                available()
            except QueryError as error:
                result = {"id": identifier, "error": str(error)}
            except ModelError as error:
                code = (
                    "invalid_query"
                    if str(error) == "invalid_query"
                    else "query_inference_deadline"
                    if str(error) == "model_deadline"
                    else "model_unavailable"
                )
                result = {"id": identifier, "error": code}
            send(peer, result)
        except (QueryError, OSError, ValueError, RecursionError, OverflowError):
            return


@contextmanager
def serving(database: str, *, enabled: bool) -> Iterator[QueryServer | None]:
    if not enabled:
        yield None
        return
    try:
        key = query_key()
    except (OSError, ValueError, QueryError):
        yield None
        return
    path = address(database)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    parent = path.parent.lstat()
    if not stat.S_ISDIR(parent.st_mode) or parent.st_uid != os.getuid() or parent.st_mode & 0o077:
        raise QueryError("model_unavailable")
    # The database's single-supervisor lock is held by the caller.
    with suppress(FileNotFoundError):
        stale = path.lstat()
        if not stat.S_ISSOCK(stale.st_mode) or stale.st_uid != os.getuid():
            raise QueryError("model_unavailable")
        path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
        listener.bind(str(path))
        try:
            path.chmod(0o600)
            listener.listen(8)
            listener.setblocking(False)
            yield QueryServer(listener, key)
        finally:
            path.unlink(missing_ok=True)
