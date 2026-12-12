"""Deterministic coverage boundaries independent of model quality."""

import pytest
from evidoc.embeddings.coverage import Encoded, cover


def test_token_overflow_reencodes_every_unicode_codepoint() -> None:
    def encode(text: str) -> Encoded:
        return Encoded(
            [0, *range(len(text)), 2], [(0, 0), *[(i, i + 1) for i in range(len(text))], (0, 0)]
        )

    text = "🪪é漢𐍈" * 249 + "TAIL"
    parts = cover(text, encode)
    assert len(parts) == 3
    assert "".join(text[a:b] for a, b, _ in parts) == text
    assert all(len(ids) <= 512 for _, _, ids in parts)
    assert all(a[1] == b[0] for a, b in zip(parts, parts[1:], strict=False))


def test_invalid_tokenizer_offset_hints_fail_closed_at_amplification_cap() -> None:
    def encode(text: str) -> Encoded:
        return Encoded([0] * (len(text) + 20), [(0, 0)] * len(text))

    with pytest.raises(ValueError, match="coverage exceeds"):
        cover("a" * 1000, encode)


def test_unencodable_codepoint_fails_instead_of_skipping_suffix() -> None:
    def encode(_text: str) -> Encoded:
        return Encoded([0] * 513, [(0, 0)] * 513)

    with pytest.raises(ValueError, match="coverage exceeds"):
        cover("œ", encode)
