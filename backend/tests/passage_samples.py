"""Build the fictional step 2 documents in all four formats, with their known sentences."""

import json
import textwrap
from html import escape
from pathlib import Path
from typing import Any

from binary_samples import docx

ROOT = Path("evals/step2_passages")
MIME = {
    "txt": "text/plain",
    "md": "text/markdown",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def load() -> list[dict[str, Any]]:
    value: list[dict[str, Any]] = json.loads((ROOT / "documents.json").read_text())
    return value


def sentences(document: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for block in document["blocks"]:
        if "h" in block:
            result.append(block["h"])
        for key in ("p", "li"):
            result.extend(block.get(key, []))
        for row in block.get("table", []):
            result.extend(row)
    return result


def pdf(pages: list[list[str]]) -> bytes:
    """Lines of text in one simple font, so the reader sees wrapped lines and no paragraphs."""
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b""]
    objects.append(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    )
    kids = []
    for lines in pages:
        content = b"BT /F1 11 Tf 14 TL 56 780 Td\n"
        for line in lines:
            raw = line.encode("cp1252")
            for mark in (b"\\", b"(", b")"):
                raw = raw.replace(mark, b"\\" + mark)
            content += b"(" + raw + b") Tj T*\n"
        content += b"ET"
        index = len(objects) + 1
        kids.append(f"{index} 0 R")
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources "
            f"<< /Font << /F1 3 0 R >> >> /Contents {index + 1} 0 R >>".encode()
        )
        objects.append(
            f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream"
        )
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    result = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, value in enumerate(objects, 1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + value + b"\nendobj\n"
    start = len(result)
    result += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        result += f"{offset:010} 00000 n \n".encode()
    result += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    )
    return bytes(result)


def build(document: dict[str, Any], fmt: str | None = None) -> bytes:
    """Render one document, by default in its own format."""
    fmt = fmt or document["format"]
    lines: list[str] = []
    body = ""
    for block in document["blocks"]:
        if "h" in block:
            heading = block["h"]
            if fmt == "md":
                lines += ["## " + heading, ""]
            elif fmt == "txt":
                lines += [heading, ""]
            else:
                lines.append(heading)
            body += (
                '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
                f"<w:r><w:t>{escape(heading)}</w:t></w:r></w:p>"
            )
            continue
        for row in block.get("table", []):
            lines.append(" | ".join(row))
        if "table" in block:
            cells = "".join(
                "<w:tr>"
                + "".join(
                    f"<w:tc><w:p><w:r><w:t>{escape(cell)}</w:t></w:r></w:p></w:tc>" for cell in row
                )
                + "</w:tr>"
                for row in block["table"]
            )
            body += f"<w:tbl>{cells}</w:tbl>"
            if fmt in ("md", "txt"):
                lines.append("")
            continue
        items = ["- " + item for item in block["li"]] if "li" in block else [" ".join(block["p"])]
        for item in items:
            wrapped = fmt == "pdf" or document.get("style") == "wrapped"
            lines += textwrap.wrap(item, 88) if wrapped else [item]
            body += f'<w:p><w:r><w:t xml:space="preserve">{escape(item)}</w:t></w:r></w:p>'
        if fmt in ("md", "txt"):
            lines.append("")
    if fmt == "docx":
        return docx(body)
    if fmt == "pdf":
        return pdf([lines[i : i + 50] for i in range(0, len(lines), 50)])
    return ("\n".join(lines).rstrip() + "\n").encode()
