"""Parent-side validation of binary parser IPC and canonical locations."""

import ctypes
import hashlib
import json
import os
import pyexpat
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from types import MappingProxyType
from typing import Literal
from xml.parsers import expat

from evidoc.parsing.limits import MAX_CHARS, MAX_INPUT, MAX_LOCATORS, MAX_PAGES, ParseFailure
from evidoc.parsing.runner import run_child
from evidoc.parsing.samples import EXPECTED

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


def _profile(fmt: Format, dependency: str) -> str:
    descriptor = (
        f"evidoc-{fmt}/{PROFILE_VERSION}:{dependency};unicode=none;lf;strict-profile;128p-1024loc"
    )
    return hashlib.sha256(descriptor.encode()).hexdigest()


LEGACY_HASHES = MappingProxyType(
    {
        "pdf": _profile("pdf", "pypdf7.3.1-expaths"),
        "docx": _profile("docx", "pypdf7.3.1-expaths"),
    }
)
# These identities name parsing behaviour. The Expat revision records where it was first
# verified. Later accepted revisions must reproduce the samples and keep the identity.
CANDIDATE_HASHES = MappingProxyType(
    {
        "pdf": _profile("pdf", "pypdf7.4.2-cpython3.13.18"),
        "docx": _profile("docx", "expat2.7.4-1ubuntu0.5-cpython3.13.18"),
    }
)
READ_HASHES = MappingProxyType(
    {fmt: frozenset((LEGACY_HASHES[fmt], CANDIDATE_HASHES[fmt])) for fmt in LEGACY_HASHES}
)
PROFILE_HASHES = CANDIDATE_HASHES
EXPAT_LIBRARY = Path("/usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2")
EXPAT_PACKAGE = "libexpat1:amd64"
# Ubuntu security revisions of Expat 2.7.4, starting with the fix for CVE-2026-154165.
EXPAT_REVISION = re.compile(r"install ok installed 2\.7\.4-1ubuntu0\.([1-9][0-9]{0,3})")
EXPAT_MINIMUM_REVISION = 6


def _loaded_expat() -> bytes:
    # Resolve the extension's own dependency, then match the live mapping to disk.
    extension = ctypes.CDLL(pyexpat.__file__)
    address = ctypes.cast(extension.XML_ParserCreate, ctypes.c_void_p).value
    if address is None:
        raise ValueError("missing Expat symbol")
    stat = EXPAT_LIBRARY.stat()
    with Path("/proc/self/maps").open() as mappings:
        for line in mappings:
            region, _, _, device, inode, *path = line.split()
            low, high = region.split("-")
            if int(low, 16) <= address < int(high, 16):
                major, minor = device.split(":")
                if (
                    path == [str(EXPAT_LIBRARY)]
                    and int(inode) == stat.st_ino
                    and os.makedev(int(major, 16), int(minor, 16)) == stat.st_dev
                ):
                    return EXPAT_LIBRARY.read_bytes()
                break
    raise ValueError("unverified Expat mapping")


def runtime_facts() -> dict[str, str]:
    import pypdf

    loaded = _loaded_expat()
    return {
        "implementation": sys.implementation.name,
        "python": sys.version.split()[0],
        "pypdf": pypdf.__version__,
        "distribution": version("pypdf"),
        "expat": expat.EXPAT_VERSION,
        "library": str(EXPAT_LIBRARY),
        "sha256": hashlib.sha256(loaded).hexdigest(),
        # The package manager records MD5. It detects drift, not a hostile root.
        "md5": hashlib.md5(loaded, usedforsecurity=False).hexdigest(),
    }


def _package_query(*args: str) -> str:
    return subprocess.run(
        ["/usr/bin/dpkg-query", *args],
        env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
        timeout=3,
    ).stdout.strip()


def expat_supported(md5: str) -> bool:
    """Accept the installed vendor file at a reviewed or later security revision."""
    status = _package_query("-W", "-f=${Status} ${Version}", EXPAT_PACKAGE)
    revision = EXPAT_REVISION.fullmatch(status)
    manifest = _package_query("--control-show", EXPAT_PACKAGE, "md5sums").splitlines()
    return (
        revision is not None
        and int(revision[1]) >= EXPAT_MINIMUM_REVISION
        and _package_query("-S", str(EXPAT_LIBRARY)) == f"{EXPAT_PACKAGE}: {EXPAT_LIBRARY}"
        and f"{md5}  {EXPAT_LIBRARY.relative_to('/')}" in manifest
    )


def _child_matches(facts: dict[str, str]) -> bool:
    # Trusted bootstrap only. Fixed samples, no document input or inspection after isolation.
    probe = (
        "import json,sys; from evidoc.parsing import child; "
        "from evidoc.parsing.contract import runtime_facts; "
        "print(json.dumps(runtime_facts()),flush=True); sys.exit(child.main())"
    )
    result = subprocess.run(
        [sys.executable, "-IB", "-c", probe, "probe-writer"],
        cwd="/",
        env={},
        input=b"/dev/null",
        capture_output=True,
        check=True,
        timeout=5,
    )
    identity, report = result.stdout.splitlines()
    observed: object = json.loads(identity)
    behaviour: object = json.loads(report)
    return observed == facts and behaviour == {
        "access": {"denied": [True, True, True], "environment_empty": True},
        "samples": dict(EXPECTED),
    }


def writer_compatible() -> bool:
    # Fail closed before claiming work. Reads and replay do not need these probes.
    try:
        facts = runtime_facts()
        return (
            facts["implementation"] == "cpython"
            and facts["python"] == "3.13.18"
            and facts["pypdf"] == facts["distribution"] == "7.4.2"
            and facts["expat"] == "expat_2.7.4"
            and expat_supported(facts["md5"])
            and _child_matches(facts)
        )
    except (OSError, ValueError, ImportError, AttributeError, subprocess.SubprocessError):
        return False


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
