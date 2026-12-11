"""Deterministic Unicode/byte provenance without database or policy mocks."""

import hashlib
from time import monotonic

import pytest
from evidoc.extraction.canonical import (
    MAX_BYTES,
    MAX_CHARS,
    MAX_LINES,
    CanonicalText,
    ExtractionFailure,
    WorkBudget,
    extract_text,
)


def canonical(raw: bytes) -> CanonicalText:
    return extract_text(raw, WorkBudget(monotonic() + 10))


@pytest.mark.parametrize(
    "raw,expected",
    [
        (b"plain", "plain"),
        (b"a\r\nb\rc\n", "a\nb\nc\n"),
        (b"\xef\xbb\xbfa", "a"),
        (b"\xef\xbb\xbf", ""),
        (b"\n\n", "\n\n"),
        (b"  a\t \r\n\r\n", "  a\t \n\n"),
        ("e\u0301 😀 漢\u2028z".encode(), "e\u0301 😀 漢\u2028z"),
        (
            b"# Heading\n<script>x</script>\n[link](https://invalid.test)",
            "# Heading\n<script>x</script>\n[link](https://invalid.test)",
        ),
        (b"a\xef\xbb\xbfb", "a\ufeffb"),
    ],
)
def test_canonical_exact_contract(raw: bytes, expected: str) -> None:
    value = canonical(raw)
    assert value.text == expected and value.sha256 == hashlib.sha256(expected.encode()).hexdigest()
    assert len(value.starts) == expected.count("\n") + 1
    assert value.payload_bytes == len(expected.encode()) + 12 * len(value.starts) + 96
    assert value == canonical(raw)
    for i, (start, end) in enumerate(zip(value.byte_starts, value.byte_ends, strict=True)):
        stop = value.starts[i + 1] if i + 1 < len(value.starts) else len(value.text)
        assert (
            raw[start:end].decode().replace("\r\n", "\n").replace("\r", "\n")
            == value.text[value.starts[i] : stop]
        )


def test_explicit_bom_multibyte_and_line_provenance_example() -> None:
    raw = b"\xef\xbb\xbf" + "é\r\nB\rC\n".encode()
    value = canonical(raw)
    assert value.text == "é\nB\nC\n"
    assert (
        value.starts == [0, 2, 4, 6]
        and value.byte_starts == [3, 7, 9, 11]
        and value.byte_ends == [7, 9, 11, 11]
    )
    for i, (start, end) in enumerate(zip(value.byte_starts, value.byte_ends, strict=True)):
        original = raw[start:end].decode().replace("\r\n", "\n").replace("\r", "\n")
        stop = value.starts[i + 1] if i + 1 < len(value.starts) else len(value.text)
        assert original == value.text[value.starts[i] : stop]


@pytest.mark.parametrize(
    "raw",
    [
        b"\xff",
        b"a\x00b",
        b"\xc3",
        b"x" * (MAX_BYTES + 1),
        b"x" * (MAX_CHARS + 1),
        b"\n" * MAX_LINES,
    ],
)
def test_invalid_encoding_controls_and_resource_bounds(raw: bytes) -> None:
    with pytest.raises(ExtractionFailure):
        canonical(raw)


def test_exact_bounds_and_no_unicode_normalization() -> None:
    assert len(canonical(("é" * MAX_CHARS).encode()).text) == MAX_CHARS
    assert len(canonical(b"\n" * (MAX_LINES - 1)).starts) == MAX_LINES
    assert canonical("e\u0301".encode()).text != "é"


def test_deadline_and_cancellation_are_checked() -> None:
    with pytest.raises(ExtractionFailure):
        extract_text(b"x", WorkBudget(0))

    def cancel() -> None:
        raise InterruptedError("controlled cancellation")

    with pytest.raises(InterruptedError):
        extract_text(b"x", WorkBudget(monotonic() + 10, cancel))
