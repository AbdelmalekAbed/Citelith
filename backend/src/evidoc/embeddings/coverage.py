"""Cover every code point with independently encoded, model-sized slices."""

from collections.abc import Callable
from dataclasses import dataclass

from evidoc.embeddings.profile import MAX_TOKENS, MAX_WINDOWS


@dataclass(frozen=True)
class Encoded:
    ids: list[int]
    offsets: list[tuple[int, int]]


def cover(body: str, encode: Callable[[str], Encoded]) -> list[tuple[int, int, list[int]]]:
    if not 1 <= len(body) <= 1000:
        raise ValueError("Invalid chunk length")
    start = 0
    result: list[tuple[int, int, list[int]]] = []
    prefix = "passage: "
    while start < len(body):
        end = len(body)
        encoded = encode(prefix + body[start:end])
        if len(encoded.ids) > MAX_TOKENS:
            offset = max((right for _, right in encoded.offsets[:480]), default=0)
            # Token offsets are hints only. Validate the exact new slice including prefix.
            end = min(end - 1, start + max(1, offset - len(prefix)))
            while end > start:
                encoded = encode(prefix + body[start:end])
                if len(encoded.ids) <= MAX_TOKENS:
                    break
                end = start + (end - start) // 2
        if end <= start or not encoded.ids or len(result) >= MAX_WINDOWS:
            raise ValueError("Token coverage exceeds supported bounds")
        result.append((start, end, encoded.ids))
        start = end
    return result
