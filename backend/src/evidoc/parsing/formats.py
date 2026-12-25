"""Isolated PDF text and a narrow WordprocessingML body profile."""

from io import SEEK_END, BytesIO
from re import compile as pattern
from re import fullmatch
from xml.etree.ElementTree import Element, TreeBuilder
from xml.parsers import expat
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from pypdf import PdfReader

from evidoc.parsing.limits import (
    MAX_CHARS,
    MAX_ENTRIES,
    MAX_ENTRY,
    MAX_EXPANDED,
    MAX_LOCATORS,
    MAX_PAGES,
    ParseFailure,
)

WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
RELS = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MAIN_PART = "word/document.xml"
DOCX_MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
ANCILLARY = {
    "[Content_Types].xml",
    "_rels/.rels",
    "word/_rels/document.xml.rels",
    "docProps/core.xml",
    "docProps/app.xml",
    "docProps/custom.xml",
    "word/styles.xml",
    "word/stylesWithEffects.xml",
    "word/fontTable.xml",
    "word/settings.xml",
    "word/webSettings.xml",
    "word/numbering.xml",
}
OPTIONAL = (
    r"(?:word/theme/theme[0-9]+\.xml|word/(?:header|footer)[0-9]+\.xml|"
    r"word/(?:footnotes|endnotes|comments)\.xml|word/media/[A-Za-z0-9_.-]+\.(?:png|jpeg|jpg|gif))"
)

# Some websites send blank lines or a byte order mark before a PDF. When the declared
# length ignores them, the end of the file is cut off by the same number of bytes.
PDF_LEAD = pattern(rb"(?:\xef\xbb\xbf|[\x00\t\n\f\r ])*")
PDF_LEAD_LIMIT = 1024
PDF_END_MISSING = pattern(rb"[\r\n]startxref[\r\n ]+[0-9]{1,10}[\r\n ]+\Z")
PDF_BLANK = b"\x00\t\n\f\r "
PDF_LATER_REVISION = pattern(
    rb"\A(?:[0-9]|xref)|[\r\n][0-9]{1,10} +[0-9]{1,5} +obj|[\r\n]startxref"
)


def w(name: str) -> str:
    return f"{{{WORD}}}{name}"


def invalid() -> None:
    raise ParseFailure("malformed_binary")


def unsupported() -> None:
    raise ParseFailure("unsupported_structure")


def xml(data: bytes) -> Element:
    parser = expat.ParserCreate(namespace_separator="}")
    builder = TreeBuilder()
    depth = nodes = 0

    def qualified(name: str) -> str:
        return "{" + name if "}" in name else name

    def start(name: str, attrs: dict[str, str]) -> None:
        nonlocal depth, nodes
        depth += 1
        nodes += 1
        if depth > 48 or nodes > 50000 or len(attrs) > 64:
            raise ParseFailure("resource_limit")
        builder.start(qualified(name), {qualified(k): v for k, v in attrs.items()})

    def end(name: str) -> None:
        nonlocal depth
        builder.end(qualified(name))
        depth -= 1

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = builder.data
    parser.StartDoctypeDeclHandler = lambda *_: invalid()
    parser.EntityDeclHandler = lambda *_: invalid()
    parser.ExternalEntityRefHandler = lambda *_: 0
    parser.Parse(data, True)
    return builder.close()


def package(raw: bytes) -> tuple[Element, dict[str, Element]]:
    if not raw.startswith(b"PK\x03\x04"):
        invalid()
    with ZipFile(BytesIO(raw)) as archive:
        entries = archive.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ParseFailure("resource_limit")
        roots: dict[str, Element] = {}
        seen: set[str] = set()
        expanded = 0
        for entry in entries:
            name = entry.orig_filename
            if (
                name != entry.filename
                or name.casefold() in seen
                or entry.flag_bits & 1
                or not (name in ANCILLARY or name == MAIN_PART or fullmatch(OPTIONAL, name))
                or entry.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
                or entry.external_attr >> 28 == 10
            ):
                invalid()
            seen.add(name.casefold())
            limit = min(MAX_ENTRY, MAX_EXPANDED - expanded)
            if entry.file_size > limit:
                raise ParseFailure("resource_limit")
            with archive.open(entry) as member:
                data = member.read(limit + 1)
            if len(data) > limit:
                raise ParseFailure("resource_limit")
            if len(data) != entry.file_size:
                invalid()
            expanded += len(data)
            if name.endswith((".xml", ".rels")):
                roots[name] = xml(data)
    types = roots["[Content_Types].xml"]
    rels = roots["_rels/.rels"]
    main = roots[MAIN_PART]
    if (
        types.tag != f"{{{TYPES}}}Types"
        or [node.get("ContentType") for node in types if node.get("PartName") == "/" + MAIN_PART]
        != [DOCX_MAIN]
        or any("macroEnabled" in node.get("ContentType", "") for node in types)
        or rels.tag != f"{{{RELS}}}Relationships"
        or [
            node.get("Target")
            for node in rels
            if node.get("Type") == OFFICE + "/officeDocument"
            and node.get("TargetMode") != "External"
        ]
        not in ([MAIN_PART], ["/" + MAIN_PART])
        or main.tag != w("document")
    ):
        invalid()
    return main, roots


def run_text(run: Element) -> str:
    parts = []
    for node in run:
        if node.tag == w("t") and len(node) == 0:
            parts.append(node.text or "")
        elif node.tag == w("tab"):
            parts.append("\t")
        elif node.tag in {w("br"), w("cr")}:
            parts.append("\n")
        elif node.tag != w("rPr"):
            unsupported()
    return "".join(parts)


def paragraph(node: Element) -> tuple[str, bool]:
    parts = []
    heading = False
    for child in node:
        if child.tag == w("pPr"):
            style = child.find(w("pStyle"))
            heading = style is not None and bool(
                fullmatch(
                    r"Heading[1-9]",
                    style.get(w("val"), ""),
                    flags=0,
                )
            )
            if any(sub.tag in {w("pPrChange"), w("sectPr")} for sub in child):
                unsupported()
        elif child.tag == w("r"):
            parts.append(run_text(child))
        elif child.tag == w("hyperlink"):
            for run in child:
                if run.tag != w("r"):
                    unsupported()
                parts.append(run_text(run))
        else:
            unsupported()
    return "".join(parts), heading


def word_parts(main: Element, roots: dict[str, Element]) -> list[list[object]]:
    if any(
        fullmatch(r"word/(?:header|footer)[0-9]+\.xml", name)
        or name in {"word/footnotes.xml", "word/endnotes.xml", "word/comments.xml"}
        for name in roots
    ):
        unsupported()
    body = main.find(w("body"))
    if body is None or len(main) != 1:
        raise ParseFailure("malformed_binary")
    parts: list[list[object]] = []
    table = paragraph_index = 0
    for block, node in enumerate(body, 1):
        if node.tag == w("p"):
            paragraph_index += 1
            text, heading = paragraph(node)
            parts.append(["heading" if heading else "paragraph", block, paragraph_index, text])
        elif node.tag == w("tbl"):
            table += 1
            row = 0
            for tr in node:
                if tr.tag in {w("tblPr"), w("tblGrid")}:
                    continue
                if tr.tag != w("tr"):
                    unsupported()
                row += 1
                column = 0
                for cell in tr:
                    if cell.tag == w("trPr"):
                        if any(
                            prop.tag in {w("gridBefore"), w("gridAfter"), w("trPrChange")}
                            for prop in cell
                        ):
                            unsupported()
                        continue
                    if cell.tag != w("tc"):
                        unsupported()
                    column += 1
                    index = 0
                    for item in cell:
                        if item.tag == w("tcPr"):
                            if any(
                                prop.tag
                                in {w("gridSpan"), w("vMerge"), w("hMerge"), w("tcPrChange")}
                                for prop in item
                            ):
                                unsupported()
                            continue
                        if item.tag != w("p"):
                            unsupported()
                        index += 1
                        parts.append(["cell", block, table, row, column, index, paragraph(item)[0]])
                        if len(parts) > MAX_LOCATORS:
                            raise ParseFailure("resource_limit")
                    if index == 0:
                        invalid()
                if column == 0:
                    invalid()
            if row == 0:
                invalid()
        elif node.tag != w("sectPr") or any(
            child.tag in {w("headerReference"), w("footerReference"), w("sectPrChange")}
            for child in node
        ):
            unsupported()
        if len(parts) > MAX_LOCATORS:
            raise ParseFailure("resource_limit")
    return parts


def pdf_body(raw: bytes) -> bytes:
    """Undo blank leading bytes and a missing end marker. Strict parsing checks the rest."""
    lead = PDF_LEAD.match(raw, 0, PDF_LEAD_LIMIT)
    body = raw[lead.end() :] if lead else raw
    if not body.startswith(b"%PDF-"):
        invalid()
    return body + b"%%EOF\n" if PDF_END_MISSING.search(body[-64:]) else body


def later_revision(pdf: PdfReader) -> bool:
    """Whether an unfinished revision follows the end marker that pypdf read from.

    pypdf searches backwards for a marker. If the last revision is cut off, it would
    otherwise return the text of an older one without an error.
    """
    pdf.stream.seek(0, SEEK_END)
    pdf._find_eof_marker(pdf.stream)
    rest = pdf.stream.read().lstrip(PDF_BLANK)[len(b"%%EOF") :]
    return PDF_LATER_REVISION.search(rest.lstrip(PDF_BLANK)) is not None


def extract_parts(mode: str, raw: bytes) -> dict[str, object]:
    operation, fmt = mode.split("-")
    parts: list[list[object]] = []
    if fmt == "pdf":
        pdf = PdfReader(BytesIO(pdf_body(raw)), strict=True)
        if pdf.is_encrypted:
            raise ParseFailure("encrypted_binary")
        if later_revision(pdf):
            invalid()
        pages = len(pdf.pages)
        if not 1 <= pages <= MAX_PAGES:
            raise ParseFailure("resource_limit")
        if operation == "parse":
            chars = 0
            for page_number, page in enumerate(pdf.pages, 1):
                content = page.extract_text(extraction_mode="plain")
                if not content.strip():
                    raise ParseFailure("pdf_text_coverage")
                chars += len(content)
                if chars > MAX_CHARS:
                    raise ParseFailure("resource_limit")
                parts.append(["page", page_number, content])
    elif fmt == "docx":
        main, roots = package(raw)
        if operation == "parse":
            parts = word_parts(main, roots)
    else:
        invalid()
    return {"parts": parts} if operation == "parse" else {"valid": True}
