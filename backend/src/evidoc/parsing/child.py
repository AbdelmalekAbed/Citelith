"""Trusted bootstrap completes before the child receives any source bytes."""

import codecs
import importlib
import json
import logging
import os
import socket
import sys
from pathlib import Path

from evidoc.parsing.formats import extract_parts
from evidoc.parsing.limits import MAX_INPUT, ParseFailure
from evidoc.parsing.samples import SAMPLES
from evidoc.parsing.sandbox import isolate


def outcome(mode: str, raw: bytes) -> dict[str, object]:
    try:
        return extract_parts(mode, raw)
    except ParseFailure as error:
        return {"error": error.code}
    except (MemoryError, RecursionError):
        return {"error": "resource_limit"}
    except Exception:
        return {"error": "malformed_binary"}


def probe(mode: str) -> object:
    if mode == "probe-writer":
        samples = {name: outcome(*sample) for name, sample in SAMPLES.items()}
        return {"access": probe("probe-access"), "samples": samples}
    if mode == "probe-access":
        path = sys.stdin.buffer.read(4096).decode("utf-8")
        denied = []
        for action in (lambda: Path(path).read_bytes(), socket.socket, os.fork):
            try:
                action()
            except PermissionError:
                denied.append(True)
            else:
                denied.append(False)
        return {"denied": denied, "environment_empty": not os.environ}
    if mode == "probe-spin":
        while True:
            pass
    if mode == "probe-output":
        for _ in range(513):
            sys.stdout.buffer.write(b"x" * 8192)
        return None
    if mode == "probe-memory":
        try:
            bytearray(300 * 1024 * 1024)
        except MemoryError:
            return {"limited": True}
    if mode == "probe-exit":
        os._exit(19)
    return None


def main() -> int:
    mode = sys.argv[1]
    os.environ.clear()  # Discard any locale variable synthesized by CPython.
    logging.disable(logging.CRITICAL)
    importlib.import_module("pypdf.filters")
    for encoding in ("cp437", "utf-16-be", "utf-16-le", "latin-1", "cp1252", "ascii", "charmap"):
        codecs.lookup(encoding)
    try:
        isolate()
    except Exception:
        return 70
    result: object
    if mode.startswith("probe-"):
        result = probe(mode)
    else:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        result = {"error": "resource_limit"} if len(raw) > MAX_INPUT else outcome(mode, raw)
    sys.stdout.buffer.write(json.dumps(result, ensure_ascii=False).encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
