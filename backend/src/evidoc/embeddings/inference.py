"""Parent controller with bounded frames and deadlines for the isolated reusable child."""

import json
import os
import selectors
import subprocess
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.embeddings.profile import FRAME_SECONDS, MAX_FRAME, PROFILE


class ModelError(Exception):
    pass


class Inference:
    def __init__(self, interpreter: Path, directory: Path, threads: int) -> None:
        self.interpreter, self.directory, self.threads = (
            interpreter.absolute(),
            directory.absolute(),
            threads,
        )
        self.child: subprocess.Popen[bytes] | None = None

    def close(self) -> None:
        child, self.child = self.child, None
        if child is not None:
            if child.poll() is None:
                with suppress(ProcessLookupError):
                    child.kill()
            child.communicate(timeout=5)

    def _exchange(self, raw: bytes, check: Callable[[], None], timeout: float) -> dict[str, Any]:
        child = self.child
        assert child is not None and child.stdout is not None and child.stdin is not None
        pending = memoryview(raw)
        collected = bytearray()
        limit = 4
        deadline = monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(child.stdout, selectors.EVENT_READ)
            if pending:
                selector.register(child.stdin, selectors.EVENT_WRITE)
            while pending or len(collected) < limit:
                check()
                left = deadline - monotonic()
                if left <= 0:
                    raise ModelError("model_deadline")
                for key, event in selector.select(min(0.1, left)):
                    if event == selectors.EVENT_WRITE:
                        pending = pending[os.write(key.fd, pending[:65536]) :]
                        if not pending:
                            selector.unregister(child.stdin)
                    else:
                        part = os.read(key.fd, min(65536, limit - len(collected)))
                        if not part:
                            raise ModelError("model_unavailable")
                        collected.extend(part)
                        if limit == 4 and len(collected) == 4:
                            size = int.from_bytes(collected)
                            if not 0 < size <= MAX_FRAME:
                                raise ModelError("model_protocol")
                            limit += size
        result: object = json.loads(collected[4:])
        if not isinstance(result, dict) or "error" in result:
            code = result.get("error") if isinstance(result, dict) else None
            if code in ("invalid_query", "coverage_limit"):
                raise ModelError(code)
            raise ModelError("model_protocol")
        return result

    def start(self) -> None:
        if self.child is not None:
            return
        self.child = subprocess.Popen(
            [
                str(self.interpreter),
                "-IB",
                str(Path(__file__).with_name("child.py").absolute()),
                str(self.directory),
                str(self.threads),
                str(os.getpid()),
            ],
            cwd="/",
            env={
                "TOKENIZERS_PARALLELISM": "false",
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
                "HF_HUB_OFFLINE": "1",
            },
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
        )
        assert self.child.stdin is not None and self.child.stdout is not None
        os.set_blocking(self.child.stdin.fileno(), False)
        os.set_blocking(self.child.stdout.fileno(), False)
        try:
            if self._exchange(b"", lambda: None, FRAME_SECONDS) != {
                "ready": PROFILE,
                "isolated": True,
            }:
                raise ModelError("model_protocol")
        except BaseException:
            self.close()
            raise

    def encode(self, bodies: list[str], check: Callable[[], None]) -> dict[str, Any]:
        raw = json.dumps(bodies, ensure_ascii=False, separators=(",", ":")).encode()
        if not 0 < len(raw) <= MAX_FRAME:
            raise ModelError("model_protocol")
        self.start()
        try:
            return self._exchange(len(raw).to_bytes(4) + raw, check, FRAME_SECONDS)
        except BaseException:
            self.close()
            raise

    def query(self, value: str, check: Callable[[], None], timeout: float) -> dict[str, Any]:
        raw = json.dumps({"query": value}, ensure_ascii=False, separators=(",", ":")).encode()
        if self.child is None or not 0 < len(raw) <= 4096:
            raise ModelError("model_unavailable")
        try:
            return self._exchange(len(raw).to_bytes(4) + raw, check, timeout)
        except BaseException as error:
            if not isinstance(error, ModelError) or str(error) != "invalid_query":
                self.close()
            raise

    def fictional_query(self, check: Callable[[], None]) -> float:
        raw = b'{"fictional_query_probe":true}'
        self.start()
        try:
            return float(
                self._exchange(len(raw).to_bytes(4) + raw, check, FRAME_SECONDS)["seconds"]
            )
        except BaseException:
            self.close()
            raise
