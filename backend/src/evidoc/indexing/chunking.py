"""Shared passage bounds, and the fixed windows of index profile 1.0.0 for comparisons."""

import hashlib
from bisect import bisect_right
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

SIZE = 1000
OVERLAP = 150
MAX_CHUNKS = 2100
MAX_CHARACTERS = 1048576
Strategy = Literal["fixed", "source"]


class IndexFailure(Exception):
    def __init__(self, status: int = 422, code: str = "index_unavailable") -> None:
        self.status, self.code = status, code
        super().__init__("Index request could not be completed")


@dataclass(frozen=True)
class Window:
    ordinal: int
    start: int
    end: int
    text: str
    sha256: str


def windows(
    canonical: str,
    boundaries: Sequence[int],
    strategy: Strategy,
    check: Callable[[], None] = lambda: None,
) -> list[Window]:
    if len(canonical) > MAX_CHARACTERS or len(boundaries) > 4097:
        raise IndexFailure(422, "resource_limit")
    if any(type(b) is not int or not 0 <= b <= len(canonical) for b in boundaries):
        raise IndexFailure()
    stops = sorted(set(boundaries))
    result: list[Window] = []
    start = 0
    while start < len(canonical):
        check()
        end = min(start + SIZE, len(canonical))
        if strategy == "source" and end < len(canonical):
            position = bisect_right(stops, end) - 1
            candidate = stops[position] if position >= 0 else 0
            if candidate >= end - 200:
                end = candidate
            else:
                for delimiter in ("\n\n", ". ", "\n", " "):
                    found = canonical.rfind(delimiter, end - 200, end)
                    if found >= end - 200:
                        end = found + len(delimiter)
                        break
        body = canonical[start:end]
        if body.strip():
            result.append(
                Window(
                    len(result) + 1,
                    start,
                    end,
                    body,
                    hashlib.sha256(body.encode("utf-8")).hexdigest(),
                )
            )
            if len(result) > MAX_CHUNKS:
                raise IndexFailure(422, "resource_limit")
        if end == len(canonical):
            break
        start = end - OVERLAP
    check()
    return result
