"""Fixed fictional files whose exact result must hold before any new binary extraction.

They cover the parser behaviour the stored profiles promise. Changing a sample or its
expected result means the behaviour changed, which needs a new profile identity.
"""

from io import BytesIO
from types import MappingProxyType
from zipfile import ZipFile, ZipInfo

WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
PACKAGE = "http://schemas.openxmlformats.org/package/2006"
OFFICE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
MAIN = "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"
BODY = (
    '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr>'
    "<w:r><w:t>Rep&#xE8;re &amp; 😀</w:t></w:r></w:p>"
    "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>セル</w:t></w:r></w:p></w:tc>"
    "<w:tc><w:p><w:r><w:t><![CDATA[a < b]]></w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
    "<!-- skipped --><w:p><w:r><w:t>One</w:t><w:tab/><w:t>two\r\nthree</w:t></w:r></w:p>"
)


def _docx(doctype: str = "", body: str = BODY) -> bytes:
    parts = {
        "[Content_Types].xml": f'<Types xmlns="{PACKAGE}/content-types">'
        f'<Override PartName="/word/document.xml" ContentType="{MAIN}"/></Types>',
        "_rels/.rels": f'<Relationships xmlns="{PACKAGE}/relationships"><Relationship Id="r1" '
        f'Target="word/document.xml" Type="{OFFICE}/officeDocument"/></Relationships>',
        "word/document.xml": f'<?xml version="1.0" encoding="UTF-8"?>{doctype}'
        f'<w:document xmlns:w="{WORD}"><w:body>{body}</w:body></w:document>',
    }
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for name, content in parts.items():
            archive.writestr(ZipInfo(name), content)
    return output.getvalue()


# Maps the byte for A to Δ, which the font encoding alone cannot give.
TO_UNICODE = b"""/CIDInit /ProcSet findresource begin
12 dict begin
begincmap
1 begincodespacerange
<00> <FF>
endcodespacerange
1 beginbfchar
<41> <0394>
endbfchar
endcmap
end
end"""


def _stream(content: bytes) -> bytes:
    return b"<< /Length %d >>\nstream\n%s\nendstream" % (len(content), content)


def _pdf(*pages: bytes, to_unicode: bytes = b"") -> bytes:
    kids = b" ".join(b"%d 0 R" % (4 + 2 * n) for n in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(pages)),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding %s>>"
        % (b"/ToUnicode %d 0 R " % (4 + 2 * len(pages)) if to_unicode else b""),
    ]
    for page in pages:
        content = b"BT /F1 12 Tf 72 720 Td (%s) Tj ET" % page
        objects += [
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources "
            b"<< /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (len(objects) + 2),
            _stream(content),
        ]
    if to_unicode:
        objects.append(_stream(to_unicode))
    result = b"%PDF-1.4\n"
    table = b"0000000000 65535 f \n"
    for number, item in enumerate(objects, 1):
        table += b"%010d 00000 n \n" % len(result)
        result += b"%d 0 obj\n%s\nendobj\n" % (number, item)
    size = len(objects) + 1
    trailer = b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, len(result))
    return result + b"xref\n0 %d\n" % size + table + trailer


# Built during trusted startup, before the parser child is isolated.
SAMPLES = MappingProxyType(
    {
        "pdf": ("parse-pdf", _pdf(rb"Caf\351 one", b"Page two")),
        # Fails unless the charmap codec is loaded before isolation, a past regression.
        "pdf-to-unicode": ("parse-pdf", _pdf(b"A one", to_unicode=TO_UNICODE)),
        "docx": ("parse-docx", _docx()),
        "docx-dtd": ("parse-docx", _docx("<!DOCTYPE d [<!ELEMENT d (a|(b,c)*)>]>")),
        "docx-external-dtd": (
            "parse-docx",
            _docx('<!DOCTYPE d SYSTEM "d.dtd" [<!ENTITY % p SYSTEM "p.ent"> %p;]>'),
        ),
        "docx-malformed": ("parse-docx", _docx(body="<w:p></w:r>")),
    }
)
EXPECTED: MappingProxyType[str, object] = MappingProxyType(
    {
        "pdf": {"parts": [["page", 1, "Café one"], ["page", 2, "Page two"]]},
        "pdf-to-unicode": {"parts": [["page", 1, "Δ one"]]},
        "docx": {
            "parts": [
                ["heading", 1, 1, "Repère & 😀"],
                ["cell", 2, 1, 1, 1, 1, "セル"],
                ["cell", 2, 1, 1, 2, 1, "a < b"],
                ["paragraph", 3, 2, "One\ttwo\nthree"],
            ]
        },
        "docx-dtd": {"error": "malformed_binary"},
        "docx-external-dtd": {"error": "malformed_binary"},
        "docx-malformed": {"error": "malformed_binary"},
    }
)
