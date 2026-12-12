"""Verify the revised source-only retrieval annotations with the existing offline parsers."""

import hashlib
import json
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.extraction.canonical import WorkBudget, extract_text
from evidoc.indexing.locators import intersections
from evidoc.parsing.contract import parse

ROOT = Path("evals/p2_3b_2/comparative")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def load(name: str) -> Any:
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def source_span(document: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Verify a frozen original and return its production-format locator metadata."""
    raw = (ROOT / document["path"]).read_bytes()
    assert sha256(raw) == document["sha256"], document["id"]
    kind = document["format"]
    if kind in ("pdf", "docx"):
        binary = parse(kind, raw, lambda: None)
        canonical = binary.text
        locations: list[dict[str, Any]] = list(binary.locations)
        span: dict[str, Any] = {"format_locators": locations}
    else:
        assert kind in ("txt", "md"), kind
        plain = extract_text(raw, WorkBudget(monotonic() + 10))
        canonical = plain.text
        ends = [*plain.starts[1:], len(canonical)]
        span = {
            "format_locators": None,
            "canonical_starts": plain.starts,
            "byte_starts": plain.byte_starts,
            "byte_ends": plain.byte_ends,
            "char_count": len(canonical),
        }
        locations = [
            {
                "kind": "line",
                "number": index,
                "start": start,
                "end": end,
                "original_line_byte_start": byte_start,
                "original_line_byte_end": byte_end,
            }
            for index, (start, end, byte_start, byte_end) in enumerate(
                zip(plain.starts, ends, plain.byte_starts, plain.byte_ends, strict=True), 1
            )
        ]
    assert canonical == document["canonical"], document["id"]
    return span, locations


def verify() -> None:
    if not __debug__:
        raise SystemExit("Run annotation verification with Python assertions enabled")
    revised = load("freeze-v2.json")
    old_freeze = load("freeze.json")
    for items in (old_freeze["files"], revised["preserved_files"], revised["revised_files"]):
        for name, expected in items.items():
            assert sha256((ROOT / name).read_bytes()) == expected, name

    documents = load("corpus.json")
    spans = {}
    family_splits: dict[str, str] = {}
    review = (ROOT / "annotation-review-v2.md").read_text(encoding="utf-8")
    for doc in documents:
        family = doc["family"]
        assert family_splits.setdefault(family, doc["split"]) == doc["split"], family
        assert doc["id"] not in spans, doc["id"]
        spans[doc["id"]], locations = source_span(doc)
        assert len(locations) > 0
        assert (
            f"```text\n{doc['canonical']}{'\n' if not doc['canonical'].endswith('\n') else ''}```"
        ) in review, doc["id"]
        assert sha256(doc["canonical"].encode()) in review, doc["id"]

    assert family_splits == revised["family_splits"]
    for split in ("development", "held_out"):
        family_docs = [doc for doc in documents if doc["split"] == split]
        assert len(family_docs) == 12 and len({doc["family"] for doc in family_docs}) == 4
        assert {doc["format"] for doc in family_docs} == {"txt", "md", "pdf", "docx"}
        assert {doc["language"] for doc in family_docs} == {"en", "fr"}

    queries = load("queries-v2.json")
    original_queries = load("queries.json")
    by_id = {doc["id"]: doc for doc in documents}
    counts = {"development": [0, 0], "held_out": [0, 0]}
    intervals = old_intervals = 0
    for original, query in zip(original_queries, queries, strict=True):
        identifier = query["id"]
        for key in ("id", "family", "split", "language", "category", "unsupported_reason"):
            assert query[key] == original[key], (identifier, key)
        assert family_splits[query["family"]] == query["split"], identifier
        assert query["query"] in review and query["review_note"] in review, identifier
        for row in original["evidence"]:
            canonical = by_id[row["document"]]["canonical"]
            assert 0 <= row["start"] < row["end"] <= len(canonical), identifier
            assert canonical[row["start"] : row["end"]] == row["quote"], identifier
            old_intervals += 1
        evidence = query["evidence"]
        counts[query["split"]][0] += 1
        if query["category"] == "unsupported":
            assert not evidence and query["unsupported_reason"], identifier
            counts[query["split"]][1] += 1
        else:
            assert evidence and query["unsupported_reason"] is None, identifier
            assert {row["group"] for row in evidence} == {
                row["group"] for row in original["evidence"]
            }, identifier
        for row in evidence:
            doc = by_id[row["document"]]
            assert doc["family"] == query["family"] and doc["split"] == query["split"], identifier
            start, end = row["start"], row["end"]
            assert 0 <= start < end <= len(doc["canonical"]), identifier
            assert doc["canonical"][start:end] == row["quote"], identifier
            actual = intersections(spans[row["document"]], start, end)
            assert actual and row["source_locators"] == actual, identifier
            assert actual[0]["intersection_start"] == start, identifier
            assert actual[-1]["intersection_end"] == end, identifier
            for left, right in zip(actual, actual[1:], strict=False):
                assert left["intersection_end"] == right["intersection_start"], identifier
            intervals += 1

    assert old_intervals == 43
    assert len(spans) == 24 and len(family_splits) == 8
    assert len(queries) == len({row["id"] for row in queries}) == 48
    assert counts == {"development": [24, 8], "held_out": [24, 8]}
    assert revised["counts"] == {
        "originals": 24,
        "questions": 48,
        "unsupported": 16,
        "gold_intervals": intervals,
    }
    assert revised["fresh_held_out_retrieval"] == "not_run"
    print(
        f"PASS: {len(spans)} offline extractions, {len(queries)} stable questions, "
        f"{intervals} exact gold intervals and locators, 16 unsupported, 8 split families"
    )


if __name__ == "__main__":
    verify()
