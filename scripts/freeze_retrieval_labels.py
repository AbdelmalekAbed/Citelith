"""Build supported fictional originals and source-first review annotations."""

import hashlib
import json
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from evidoc.parsing.contract import parse

ROOT = Path("evals/p2_3b_2/comparative")


def pdf(lines: list[str]) -> bytes:
    def literal(value: str) -> bytes:
        return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)").encode("cp1252")

    content = (
        b"BT /F1 10 Tf 45 750 Td 20 TL\n"
        + b"\nT* ".join(b"(" + literal(line) + b") Tj" for line in lines)
        + b"\nET"
    )
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length " + str(len(content)).encode() + b" >>\nstream\n" + content + b"\nendstream",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return bytes(output)


def docx(path: Path, lines: list[str]) -> None:
    package = "http://schemas.openxmlformats.org/package/2006"
    openxml = "http://schemas.openxmlformats.org"
    paragraphs = "".join(f"<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>" for line in lines)
    files = {
        "[Content_Types].xml": (
            f'<Types xmlns="{package}/content-types"><Override PartName="/word/document.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            f'<Relationships xmlns="{package}/relationships"><Relationship Id="rId1" '
            'Target="word/document.xml" '
            f'Type="{openxml}/officeDocument/2006/relationships/officeDocument"/></Relationships>'
        ),
        "word/document.xml": (
            f'<w:document xmlns:w="{openxml}/wordprocessingml/2006/main">'
            f"<w:body>{paragraphs}</w:body></w:document>"
        ),
    }
    with zipfile.ZipFile(path, "x") as archive:
        for name, value in files.items():
            archive.writestr(zipfile.ZipInfo(name), value)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(filename: str, value: object) -> None:
    ROOT.joinpath(filename).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")


def main() -> None:
    if ROOT.joinpath("freeze.json").exists():
        raise SystemExit("Frozen files already exist")
    ROOT.joinpath("corpus").mkdir(exist_ok=True)
    corpus: list[dict[str, Any]] = []
    queries = []
    review = [
        "# P2.3b.2 annotation review",
        "",
        "Questions and source intervals were authored before retrieval on these families.",
        "Please review whether each interval supports the entire question, whether alternatives",
        "are equivalent and whether the unsupported questions are genuinely unsupported.",
        "The reviews below are Codex-authored. Independent acceptance is pending.",
        "",
    ]
    for family in json.loads(ROOT.joinpath("labels.json").read_text()):
        label, split, language = (family[key] for key in ("id", "split", "language"))
        review.extend([f"## {label} · {split} · {language}", ""])
        sources = []
        for index, (extension, *lines) in enumerate(family["documents"]):
            identifier = f"{label}-{index + 1}"
            file = f"corpus/{identifier}.{extension}"
            path = ROOT / file
            if extension == "pdf":
                path.write_bytes(pdf(lines))
            elif extension == "docx":
                docx(path, lines)
            else:
                path.write_text("\n".join(lines) + "\n")
            if extension == "pdf":
                canonical = parse("pdf", path.read_bytes(), lambda: None).text
            elif extension == "docx":
                canonical = parse("docx", path.read_bytes(), lambda: None).text
            else:
                canonical = path.read_text()
            record = {
                "id": identifier,
                "family": label,
                "split": split,
                "language": language,
                "path": file,
                "format": extension,
                "sha256": digest(path),
                "canonical": canonical,
            }
            corpus.append(record)
            sources.append((record, lines))
            review.append(f"- {identifier} · {lines[0]} · [Original]({file})")
        review.append("")
        for index, (question, category, matches, *rationale) in enumerate(family["questions"], 1):
            identifier = f"{label}-q{index}"
            evidence = []
            review.extend([f"### {identifier}", "", question, ""])
            for number, (doc, line) in enumerate(matches, 1):
                record, lines = sources[doc]
                quote = lines[line]
                start = record["canonical"].index(quote)
                assert record["canonical"].count(quote) == 1
                end = start + len(quote)
                group = str(number) if category == "multi" else "1"
                kind = {"pdf": "physical page 1", "docx": f"paragraph {line + 1}"}.get(
                    record["format"], f"line {line + 1}"
                )
                evidence.append(
                    {
                        "document": record["id"],
                        "group": group,
                        "start": start,
                        "end": end,
                        "quote": quote,
                        "location": kind,
                    }
                )
                review.append(
                    f"- Group {group} · {record['id']} · {kind} · `[{start}, {end})` · “{quote}”"
                )
            if rationale:
                review.append(rationale[0])
            if len(matches) > 1 and category != "multi":
                review.append(
                    "Both passages are accepted alternatives for the same evidence group."
                )
            review.append("")
            queries.append(
                {
                    "id": identifier,
                    "family": label,
                    "split": split,
                    "language": language,
                    "category": category,
                    "query": question,
                    "evidence": evidence,
                    "unsupported_reason": rationale[0] if rationale else None,
                }
            )
    review.extend(
        [
            "## Labels for particular review",
            "",
            "- Review whether prohibitions apply to the location and state in each question.",
            "- Some exact-identifier alternatives use a reciprocal mapping from a shift log.",
            "- Multi-evidence questions require both separately sourced groups.",
            "- Spring, morning and neighboring-site policies can be close distractors.",
            "  Check which policy applies and whether similar numbers make a question ambiguous.",
            "",
        ]
    )
    emit("corpus.json", corpus)
    emit("queries.json", queries)
    ROOT.joinpath("annotation-review.md").write_text("\n".join(review))
    frozen = sorted(
        [
            "labels.json",
            "corpus.json",
            "queries.json",
            "annotation-review.md",
            *(row["path"] for row in corpus),
        ]
    )
    emit(
        "freeze.json",
        {
            "purpose": "Fictional source intervals with development-only comparative execution",
            "files": {name: digest(ROOT / name) for name in frozen},
        },
    )
    print(f"Frozen {len(corpus)} originals and {len(queries)} questions")


if __name__ == "__main__":
    main()
