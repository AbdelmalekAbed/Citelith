"""Offline post-run consistency check. No scoring changes or database access."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from freeze import ROOT, read, validate
from metrics import MODES, Row, score


def lines(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_text().splitlines()]


def main() -> None:
    validate()
    results = ROOT / "development"
    docs = read("canonical.json")
    parts = read("partitions.json")
    gold = read("annotations.json")
    quality = lines(results / "quality.jsonl")
    timing = lines(results / "timing.jsonl")
    cold = read("development/cold.json")
    assert cold["id"] == "Q01" and cold["mode"] == "semantic"
    assert all(parts[x["id"]] == "development" for x in [*quality, *timing, cold])
    ordered = [f"Q{i:02}" for i in range(1, 41)]
    for cycle, entries in [(0, quality), (1, timing[:120]), (2, timing[120:])]:
        expected = [
            (q, MODES[(i + j + cycle) % 3])
            for i, q in enumerate(ordered[::-1] if cycle == 1 else ordered)
            for j in range(3)
        ]
        assert [(r["id"], r["mode"]) for r in entries] == expected
        assert all(x.get("cycle", 0) == cycle and x["ms"] > 0 for x in entries)
    seen = set()
    scored = read("development/scored.json")
    for request, record in zip(quality, scored, strict=True):
        assert record == {**request, **score(gold[request["id"]], request)}
        for hit in request["hits"]:
            doc = docs[hit["document"]]
            assert doc["split"] == "development"
            piece = doc["text"][hit["start"] : hit["end"]]
            assert hashlib.sha256(piece.encode()).hexdigest() == hit["sha256"]
            assert {k: hit[k] for k in ("ordinal", "start", "end")} in doc["chunks"]
            seen.add((doc["id"], hit["start"], hit["end"]))
    nav = read("development/navigation.json")
    assert seen <= {(x["document"], x["start"], x["end"]) for x in nav}
    denied = read("development/denials.json")
    assert len(nav) == denied["after_deletion"] + denied["remaining_denied_after_revocation"]
    assert len(denied["formats"]) == 4
    charts = list((results / "charts").glob("*.svg"))
    assert len(charts) == 6
    for path in charts:
        root = ElementTree.parse(path).getroot()
        assert root.attrib["role"] == "img"
    receipt: dict[str, Any] = read("../../docs/reports/P3.2-E-validation.json")
    for name, digest in receipt["result_sha256"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
    for name, key in [("freeze.json", "freeze_sha256"), ("annotation-review.md", "review_sha256")]:
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == receipt[key]
    print(
        "Quality, repeats and process-cold probe:",
        Counter(x["status"] for x in [*quality, *timing, cold]),
    )
    print("Verified development preview references:", len(nav))


if __name__ == "__main__":
    main()
