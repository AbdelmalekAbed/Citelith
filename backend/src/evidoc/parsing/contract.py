"""Parent-side validation of binary parser IPC and canonical locations."""

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from evidoc.parsing.limits import MAX_CHARS, MAX_INPUT, MAX_LOCATORS, MAX_PAGES, ParseFailure
from evidoc.parsing.runner import run_child

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
Format = Literal["pdf", "docx"]
Locator = dict[str, int | str]
ERRORS = {
    "resource_limit",
    "encrypted_binary",
    "malformed_binary",
    "unsupported_structure",
    "pdf_text_coverage",
}
PROFILE_VERSION = "1.0.0"
PROFILE_HASHES = {
    fmt: hashlib.sha256(
        f"evidoc-{fmt}/1.0.0:pypdf7.3.1-expaths;unicode=none;lf;strict-profile;128p-1024loc".encode()
    ).hexdigest()
    for fmt in ("pdf", "docx")
}


@dataclass(frozen=True)
class StructuredText:
    text: str
    locations: list[Locator]
    sha256: str


def format_for(mime: str) -> Format | None:
    if mime == PDF:
        return "pdf"
    if mime == DOCX:
        return "docx"
    return None


def response(data: bytes) -> dict[str, object]:
    try:
        value = json.loads(data)
    except (ValueError, UnicodeError, RecursionError):
        raise ParseFailure("parser_failed") from None
    if not isinstance(value, dict):
        raise ParseFailure("parser_failed")
    if set(value) == {"error"}:
        error = value["error"]
        raise ParseFailure(error if isinstance(error, str) and error in ERRORS else "parser_failed")
    return value


def validate_original(fmt: Format, raw: bytes, cancelled: Callable[[], None]) -> None:
    if response(run_child("validate-" + fmt, raw, cancelled)) != {"valid": True}:
        raise ParseFailure("parser_failed")


def validate_parts(fmt: Format, message: bytes) -> StructuredText:
    payload = response(message)
    parts = payload.get("parts")
    if set(payload) != {"parts"} or not isinstance(parts, list):
        raise ParseFailure("parser_failed")
    if not 1 <= len(parts) <= (MAX_PAGES if fmt == "pdf" else MAX_LOCATORS):
        raise ParseFailure("empty_text" if not parts else "resource_limit")

    locations: list[Locator] = []
    texts: list[str] = []
    position = 0
    previous: tuple[int, ...] = ()
    for index, part in enumerate(parts, 1):
        if not isinstance(part, list) or len(part) < 3:
            raise ParseFailure("parser_failed")
        kind, *path, source = part
        if not isinstance(source, str) or any(
            type(n) is not int or not 1 <= n <= 50000 for n in path
        ):
            raise ParseFailure("parser_failed")
        location: Locator = {"kind": kind} if isinstance(kind, str) else {}
        if fmt == "pdf" and kind == "page" and path == [index]:
            location["page"] = index
            if not source.strip():
                raise ParseFailure("pdf_text_coverage")
        elif fmt == "docx" and kind in ("paragraph", "heading") and len(path) == 2:
            location.update(block=path[0], paragraph=path[1])
        elif fmt == "docx" and kind == "cell" and len(path) == 5:
            location.update(zip(("block", "table", "row", "cell", "paragraph"), path, strict=True))
        else:
            raise ParseFailure("parser_failed")
        coords = tuple(path)
        if coords <= previous:
            raise ParseFailure("parser_failed")
        previous = coords
        canonical = source.replace("\r\n", "\n").replace("\r", "\n")
        if any(
            (ord(c) < 32 and c not in "\t\n") or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF
            for c in canonical
        ):
            raise ParseFailure("unsupported_structure")
        if index < len(parts):
            canonical += "\n"
        end = position + len(canonical)
        if end > MAX_CHARS:
            raise ParseFailure("resource_limit")
        location.update(start=position, end=end)
        locations.append(location)
        texts.append(canonical)
        position = end
    text = "".join(texts)
    if not text.strip():
        raise ParseFailure("empty_text")
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_INPUT:
        raise ParseFailure("resource_limit")
    return StructuredText(text, locations, hashlib.sha256(encoded).hexdigest())


def parse(fmt: Format, raw: bytes, cancelled: Callable[[], None]) -> StructuredText:
    return validate_parts(fmt, run_child("parse-" + fmt, raw, cancelled))
