import json
from pathlib import Path

import pytest
from binary_samples import docx, pdf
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
