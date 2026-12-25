import json
import re
from pathlib import Path

import pytest
from binary_samples import docx, pdf
from evidoc.parsing.child import outcome
from evidoc.parsing.contract import parse, validate_original, validate_parts
from evidoc.parsing.limits import ParseFailure


def test_physical_pages_are_exact_and_deterministic() -> None:
    raw = pdf("First page", "Second page")
    validate_original("pdf", raw, lambda: None)
    result = parse("pdf", raw, lambda: None)
    assert result == parse("pdf", raw, lambda: None)
    assert result.text == "First page\nSecond page"
    assert result.locations == [
        {"kind": "page", "start": 0, "end": 11, "page": 1},
        {"kind": "page", "start": 11, "end": 22, "page": 2},
    ]


def test_isolated_pdf_decodes_single_byte_to_unicode_map() -> None:
    # An original PDF with a bfchar map and no embedded font.
    raw = (Path(__file__).parent / "fixtures/p51/charmap.pdf").read_bytes()
    validate_original("pdf", raw, lambda: None)
    result = parse("pdf", raw, lambda: None)
    assert result.text == "Café"
    assert result.locations == [{"kind": "page", "page": 1, "start": 0, "end": 4}]


@pytest.mark.parametrize(
    ("lead", "cut"),
    [
        (b"\n\n\n\n", 4),  # The real case: the end lost as many bytes as the start gained.
        (b"\xef\xbb\xbf", 3),
        (b"\xef\xbb\xbf\r\n \t", 0),
        (b"\n" * 1024, 0),
        (b"", 6),  # The end marker is missing, but the offset before it is complete.
    ],
)
def test_pdf_with_blank_start_or_cut_end_marker_matches_intact_file(lead: bytes, cut: int) -> None:
    intact = pdf("First page", "Second page")
    damaged = lead + intact[: len(intact) - cut]
    validate_original("pdf", damaged, lambda: None)
    assert parse("pdf", damaged, lambda: None) == parse("pdf", intact, lambda: None)


def revised(old: bytes) -> bytes:
    """Append an incremental revision that replaces the only page's text."""
    offset = int(old.split()[-2])
    content = b"BT /F1 12 Tf 72 720 Td (New text) Tj ET"
    obj = b"5 0 obj\n<< /Length %d >>\nstream\n%s\nendstream\nendobj\n" % (len(content), content)
    return (
        old
        + obj
        + (
            b"xref\n5 1\n%010d 00000 n \ntrailer\n<< /Size 6 /Root 1 0 R /Prev %d >>\n"
            b"startxref\n%d\n%%%%EOF\n" % (len(old), offset, len(old) + len(obj))
        )
    )


def shifted(raw: bytes, count: int) -> bytes:
    """Add blank lines to the start and count every offset from the first blank line."""
    raw = re.sub(rb"(\d{10})(?= 00000 n)", lambda m: b"%010d" % (int(m[0]) + count), raw)
    raw = re.sub(rb"(?<=startxref\n)\d+", lambda m: b"%d" % (int(m[0]) + count), raw)
    return b"\n" * count + raw


def test_pdf_cut_inside_its_last_revision_never_returns_the_older_text() -> None:
    old = pdf("Old text")
    new = revised(old)
    current = {"parts": [["page", 1, "New text"]]}
    assert outcome("parse-pdf", new) == current
    for size in range(len(old) + 1, len(new)):
        # Only the end marker can be missing. Any earlier cut loses part of the revision.
        expected = current if size >= len(new) - 6 else {"error": "malformed_binary"}
        assert outcome("parse-pdf", new[:size]) == expected, size


def test_unrelated_text_after_the_end_marker_is_still_ignored() -> None:
    raw = pdf("Old text") + b"<!-- 12 ms -->\n"
    assert parse("pdf", raw, lambda: None).text == "Old text"


@pytest.mark.parametrize(
    "damage",
    ["text", "limit", "offset", "content", "keyword", "wrong-offset", "shifted", "revision"],
)
def test_pdf_with_other_damage_is_still_rejected(damage: str) -> None:
    intact = pdf("First page", "Second page")
    unmarked = intact.removesuffix(b"%%EOF\n")
    raw = {
        "text": b"Warning: failed\n" + intact,
        "limit": b"\n" * 1025 + intact,
        "offset": intact[:-8],  # The last digit of the final offset is lost.
        "content": b"\n" * 200 + intact[:-200],
        "keyword": unmarked.replace(b"\nstartxref", b"\nnotstartxref"),
        "wrong-offset": re.sub(rb"\d+\n\Z", b"12\n", unmarked),
        "shifted": shifted(intact, 4),
        "revision": revised(pdf("Old text"))[:-60],
    }[damage]
    with pytest.raises(ParseFailure, match="malformed_binary"):
        validate_original("pdf", raw, lambda: None)


def test_docx_locates_headings_cells_and_paragraphs_in_order() -> None:
    raw = docx()
    validate_original("docx", raw, lambda: None)
    result = parse("docx", raw, lambda: None)
    assert result == parse("docx", raw, lambda: None)
    assert [result.text[int(loc["start"]) : int(loc["end"])] for loc in result.locations] == [
        "Repère\n",
        "セル 😀\n",
        "Second cell\n",
        "Final paragraph",
    ]
    assert result.locations == [
        {"kind": "heading", "block": 1, "paragraph": 1, "start": 0, "end": 7},
        {
            "kind": "cell",
            "block": 2,
            "table": 1,
            "row": 1,
            "cell": 1,
            "paragraph": 1,
            "start": 7,
            "end": 12,
        },
        {
            "kind": "cell",
            "block": 2,
            "table": 1,
            "row": 1,
            "cell": 2,
            "paragraph": 1,
            "start": 12,
            "end": 24,
        },
        {"kind": "paragraph", "block": 3, "paragraph": 2, "start": 24, "end": 39},
    ]


@pytest.mark.parametrize("pages", [("",), ("With text", "")])
def test_pdf_with_missing_text_pages_has_no_result(pages: tuple[str, ...]) -> None:
    raw = pdf(*pages)
    validate_original("pdf", raw, lambda: None)
    with pytest.raises(ParseFailure, match="pdf_text_coverage"):
        parse("pdf", raw, lambda: None)


@pytest.mark.parametrize("extra", ["../outside.xml", "word/document.XML", "word/vbaProject.bin"])
def test_unsafe_or_unexpected_archive_parts_are_rejected(extra: str) -> None:
    with pytest.raises(ParseFailure, match="malformed_binary"):
        validate_original("docx", docx(extra={extra: b"<x/>"}), lambda: None)


def test_dtd_declarations_are_rejected_before_any_entity_use() -> None:
    with pytest.raises(ParseFailure, match="malformed_binary"):
        validate_original("docx", docx(dtd="<!DOCTYPE doc>"), lambda: None)


def test_expanded_archive_entry_bound() -> None:
    raw = docx(extra={"word/media/fiction.png": b"x" * (4 * 1024 * 1024 + 1)})
    with pytest.raises(ParseFailure, match="resource_limit"):
        validate_original("docx", raw, lambda: None)


def test_unsupported_docx_is_retained_but_has_no_partial_result() -> None:
    raw = docx("<w:p><w:ins><w:r><w:t>Revision</w:t></w:r></w:ins></w:p>")
    validate_original("docx", raw, lambda: None)
    with pytest.raises(ParseFailure, match="unsupported_structure"):
        parse("docx", raw, lambda: None)


@pytest.mark.parametrize(
    "parts",
    [
        [["page", 2, "wrong page"]],
        [["page", 1, "ok"], ["page", 1, "repeated"]],
        [["heading", 1, 1, "wrong format"]],
        [["page", True, "not a page number"]],
    ],
)
def test_parent_rejects_untrusted_location_records(parts: list[list[object]]) -> None:
    with pytest.raises(ParseFailure, match="parser_failed"):
        validate_parts("pdf", json.dumps({"parts": parts}).encode())


def test_fixed_binary_profiles() -> None:
    from evidoc.parsing.contract import (
        CANDIDATE_HASHES,
        LEGACY_HASHES,
        PROFILE_HASHES,
        PROFILE_VERSION,
        READ_HASHES,
    )

    assert PROFILE_VERSION == "1.0.0"
    assert PROFILE_HASHES is CANDIDATE_HASHES
    assert LEGACY_HASHES == {
        "pdf": "2c89da8ee92a795a218c7acaf891046c70b4b9c0fa713b6b466a32ff6fcb0efa",
        "docx": "58a7e52d2275c159bcf65b1a86d6bd346c8008dcab8ab530afcf767365ffbe2b",
    }
    assert CANDIDATE_HASHES == {
        "pdf": "41b83a4b9d03b8a36de1af14e6b6bc35bfb6c5593da9c291e08909a4ee8197c6",
        "docx": "149f0440146fef610dabd12e9c21e53fe3c52b3781a61f062ab1cb6261531514",
    }
    assert {
        fmt: {LEGACY_HASHES[fmt], CANDIDATE_HASHES[fmt]} for fmt in ("pdf", "docx")
    } == READ_HASHES
