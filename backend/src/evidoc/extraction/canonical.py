"""Versioned code-point/byte provenance. Never interpret Markdown or normalize Unicode."""

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from time import monotonic

NAME = "evidoc-text"
VERSION = "1.0.0"
POLICY = (
    b"evidoc-text/1.0.0:utf8-sig;crlf-cr=lf;unicode=none;"
    b"lines=retain-final;codepoints;limits=1048576,4096;empty=reject"
)
CONFIG = hashlib.sha256(POLICY).hexdigest()
MAX_BYTES = 2 * 1024 * 1024
MAX_CHARS = 1024 * 1024
MAX_LINES = 4096


class ExtractionFailure(Exception):
    def __init__(self, status: int = 422, code: str = "processing_error") -> None:
        self.status, self.code = status, code
        super().__init__("Text extraction could not be completed")


@dataclass
class WorkBudget:
    deadline: float
    cancelled: Callable[[], None] = lambda: None

    def check(self) -> None:
        self.cancelled()
        if monotonic() >= self.deadline:
            raise ExtractionFailure(503, "deadline")


@dataclass(frozen=True)
class CanonicalText:
    text: str
    starts: list[int]
    byte_starts: list[int]
    byte_ends: list[int]
    sha256: str

    @property
    def payload_bytes(self) -> int:
        return len(self.text.encode("utf-8")) + 12 * len(self.starts) + 96


def extract_text(raw: bytes, budget: WorkBudget) -> CanonicalText:
    budget.check()
    if len(raw) > MAX_BYTES:
        raise ExtractionFailure(422, "resource_limit")
    try:
        decoded = raw.decode("utf-8-sig", errors="strict")
    except UnicodeError:
        raise ExtractionFailure(422, "invalid_text") from None
    if len(decoded) > MAX_CHARS:
        raise ExtractionFailure(422, "resource_limit")
    if any((ord(c) < 32 and c not in "\t\r\n") or ord(c) == 127 for c in decoded):
        raise ExtractionFailure(422, "invalid_text")
    canonical = decoded.replace("\r\n", "\n").replace("\r", "\n")
    if canonical.count("\n") + 1 > MAX_LINES:
        raise ExtractionFailure(422, "resource_limit")
    starts, byte_starts, byte_ends = [0], [3 if raw.startswith(b"\xef\xbb\xbf") else 0], []
    cursor, position = byte_starts[0], 0
    for delimiter in re.finditer(b"\r\n|\r|\n", raw):
        budget.check()
        position += len(raw[cursor : delimiter.start()].decode("utf-8")) + 1
        starts.append(position)
        byte_ends.append(delimiter.end())
        byte_starts.append(delimiter.end())
        cursor = delimiter.end()
    byte_ends.append(len(raw))
    encoded = canonical.encode("utf-8")
    if len(encoded) > MAX_BYTES:
        raise ExtractionFailure(422, "resource_limit")
    budget.check()
    return CanonicalText(
        canonical, starts, byte_starts, byte_ends, hashlib.sha256(encoded).hexdigest()
    )
