"""Intersect chunks with complete immutable source locations without inventing bytes."""

from bisect import bisect_right
from collections.abc import Mapping
from typing import Any


def intersections(span: Mapping[str, Any], start: int, end: int) -> list[dict[str, Any]]:
    if span["format_locators"] is not None:
        return [
            {
                **location,
                "intersection_start": max(start, location["start"]),
                "intersection_end": min(end, location["end"]),
            }
            for location in span["format_locators"]
            if location["start"] < end and location["end"] > start
        ]
    starts = span["canonical_starts"]
    first = max(0, bisect_right(starts, start) - 1)
    result = []
    for index in range(first, len(starts)):
        left = starts[index]
        right = starts[index + 1] if index + 1 < len(starts) else span["char_count"]
        if left >= end:
            break
        if right <= start:
            continue
        result.append(
            {
                "kind": "line",
                "number": index + 1,
                "start": left,
                "end": right,
                "original_line_byte_start": span["byte_starts"][index],
                "original_line_byte_end": span["byte_ends"][index],
                "intersection_start": max(start, left),
                "intersection_end": min(end, right),
            }
        )
    return result
