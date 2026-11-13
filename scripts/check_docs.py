"""Check repository-relative Markdown file/anchor links without dependencies."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
documents = sorted(ROOT.glob("*.md")) + sorted((ROOT / "docs").rglob("*.md"))


def slug(value: str) -> str:
    return re.sub(r"[^\w\- ]", "", value.strip().lower()).replace(" ", "-")


links = 0
for document in documents:
    content = document.read_text()
    assert content.strip(), f"Empty document: {document.relative_to(ROOT)}"
    assert content.count("```") % 2 == 0, f"Unbalanced fence: {document.relative_to(ROOT)}"
    for target in re.findall(r"\]\(([^)]+)\)", content):
        if "://" in target or target.startswith("mailto:"):
            continue
        path, separator, anchor = target.partition("#")
        resolved = (document.parent / path).resolve() if path else document.resolve()
        assert resolved.is_relative_to(ROOT) and resolved.exists(), (
            f"Broken relative link: {document.relative_to(ROOT)} -> {target}"
        )
        if separator:
            headings = {slug(h) for h in re.findall(r"^#{1,6} (.+)$", resolved.read_text(), re.M)}
            assert anchor in headings, f"Missing anchor: {target}"
        links += 1
print(f"PASS: {len(documents)} Markdown documents; {links} relative links; balanced fences")
