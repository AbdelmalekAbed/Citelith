"""Stream bounded bytes to a protected parser and always reap the child."""

import os
import selectors
import signal
import subprocess
import sys
from collections.abc import Callable
from contextlib import suppress
from time import monotonic

from evidoc.parsing.limits import MAX_INPUT, MAX_OUTPUT, WALL_SECONDS, ParseFailure


def run_child(
    mode: str,
    raw: bytes,
    cancelled: Callable[[], None] = lambda: None,
    *,
    wall: float = WALL_SECONDS,
) -> bytes:
    if len(raw) > MAX_INPUT:
        raise ParseFailure("resource_limit")
    deadline = monotonic() + wall
    cancelled()
    with subprocess.Popen(
        [sys.executable, "-IB", "-m", "evidoc.parsing.child", mode],
        cwd="/",
        env={},
        close_fds=True,
        start_new_session=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ) as child:
        try:
            assert child.stdin is not None and child.stdout is not None
            output = bytearray()
            remaining = memoryview(raw)
            os.set_blocking(child.stdin.fileno(), False)
            os.set_blocking(child.stdout.fileno(), False)
            with selectors.DefaultSelector() as selector:
                selector.register(child.stdout, selectors.EVENT_READ)
                if remaining:
                    selector.register(child.stdin, selectors.EVENT_WRITE)
                else:
                    child.stdin.close()
                while selector.get_map() or child.poll() is None:
                    cancelled()
                    available = deadline - monotonic()
                    if available <= 0:
                        raise ParseFailure("parser_deadline")
                    for key, event in selector.select(min(available, 0.025)):
                        if event == selectors.EVENT_WRITE:
                            try:
                                remaining = remaining[os.write(key.fd, remaining[:65536]) :]
                            except BrokenPipeError:
                                remaining = remaining[:0]
                            except BlockingIOError:
                                continue
                            if not remaining:
                                selector.unregister(child.stdin)
                                child.stdin.close()
                        else:
                            try:
                                part = os.read(key.fd, min(65536, MAX_OUTPUT + 1 - len(output)))
                            except BlockingIOError:
                                continue
                            output.extend(part)
                            if len(output) > MAX_OUTPUT:
                                raise ParseFailure("resource_limit")
                            if not part:
                                selector.unregister(child.stdout)
            if child.returncode != 0:
                raise ParseFailure(
                    "parser_unavailable" if child.returncode == 70 else "parser_failed"
                )
            return bytes(output)
        finally:
            # The kernel policy denies all descendant creation. Signal the child
            # session as well for failures during trusted interpreter startup.
            if child.poll() is None:
                with suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
            child.wait()
