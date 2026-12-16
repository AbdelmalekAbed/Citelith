"""CR-01 v2 freeze over the unchanged v1 audit. This module cannot send a query.

`seal` derives the v2 annotations and questions from the frozen v1 files, renders the
v2 review and writes the v2 manifest. Without arguments it validates v1, then v2.
"""

import hashlib
import json
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import freeze

ROOT = freeze.ROOT
V2 = {"annotations.json": "annotations-v2.json", "questions.json": "questions-v2.json"}
REVIEW = "annotation-review-v2.md"
MANIFEST = "freeze-v2.json"
RATIONALE = (
    "The route book records completed deliveries for the first twelve trading days; "
    "its Haven / doorstep total is 517. spool-b lists parcel credits, which no source "
    "equates with delivered parcels."
)
CORRECTIONS = [
    dict(
        id="CR-01",
        date="2026-12-16",
        question="Q68",
        partition="held_out",
        removed_span=dict(document="spool-b", start=1439, end=1461, grade=3),
        retained_span=dict(document="spool-a", start=3415, end=3524, grade=3),
        removed_tags=["alternative"],
        reason="spool-b records parcel credits; no canonical source establishes "
        "equivalence between credits and delivered parcels.",
    )
]
NOTE = (
    "CR-01 (2026-12-16): Q68 no longer accepts spool-b [1439,1461) as sufficient "
    "evidence. That row lists parcel credits, and no source equates credits with "
    "delivered parcels. spool-a [3415,3524) is retained and the rationale is "
    "updated. Q68 loses its 'alternative' tag. Every other question, span, source, "
    "partition and setting is identical to v1, which remains frozen."
)


def raw(name: str) -> Any:
    return json.loads((ROOT / name).read_bytes())


def sha(name: str) -> str:
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


@contextmanager
def v2(output: Path = ROOT) -> Iterator[None]:
    """Point the reused v1 logic at the v2 data; optionally redirect its review output."""
    saved = freeze.read, freeze.ROOT
    freeze.read = lambda name: raw(V2.get(name, name))
    freeze.ROOT = output
    try:
        yield
    finally:
        freeze.read, freeze.ROOT = saved


def expected_q68(old: Any) -> Any:
    [alternatives] = old["groups"]
    kept = [s for s in alternatives if s["document"] == "spool-a"]
    dropped = [s for s in alternatives if s["document"] == "spool-b"]
    assert len(alternatives) == 2 and len(kept) == len(dropped) == 1
    assert (dropped[0]["start"], dropped[0]["end"]) == (1439, 1461)
    assert (kept[0]["start"], kept[0]["end"]) == (3415, 3524)
    return {**old, "groups": [kept], "rationale": RATIONALE}


def expected_questions(old: list[Any]) -> list[Any]:
    [q68] = [q for q in old if q["id"] == "Q68"]
    assert q68["tags"] == ["en-en", "alternative"]
    return [q if q["id"] != "Q68" else {**q, "tags": ["en-en"]} for q in old]


def derive() -> None:
    annotations = raw("annotations.json")
    annotations["Q68"] = expected_q68(annotations["Q68"])
    freeze.save(V2["annotations.json"], annotations)
    freeze.save(V2["questions.json"], expected_questions(raw("questions.json")))


def render() -> None:
    with tempfile.TemporaryDirectory() as directory, v2(Path(directory)):
        freeze.review()
        text = (Path(directory) / "annotation-review.md").read_text()
    head = "# Evidoc · P3.2-E · Annotation review v1\n\n"
    assert text.count(head) == 1 and text.startswith(head)
    first, rest = text[len(head) :].split("\n\n", 1)
    text = head.replace("v1", "v2") + first + "\n\n" + NOTE + "\n\n" + rest
    with (ROOT / REVIEW).open("x") as f:
        f.write(text)


def hashes() -> dict[str, str]:
    rename = {**V2, "annotation-review.md": REVIEW}
    return {n: sha(n) for n in [rename.get(k, k) for k in freeze.hashes()] + ["freeze_v2.py"]}


def compare() -> None:
    old, new = raw("annotations.json"), raw(V2["annotations.json"])
    assert old.keys() == new.keys()
    assert {k: v for k, v in old.items() if k != "Q68"} == {
        k: v for k, v in new.items() if k != "Q68"
    }
    assert new["Q68"] == expected_q68(old["Q68"])
    assert raw(V2["questions.json"]) == expected_questions(raw("questions.json"))
    assert raw("partitions.json")["Q68"] == "held_out"


def validate() -> dict[str, int]:
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    freeze.validate()
    compare()
    manifest = raw(MANIFEST)
    assert manifest["base"] == dict(manifest="freeze.json", sha256=sha("freeze.json"))
    assert manifest["files"] == hashes()
    assert manifest["corrections"] == json.loads(json.dumps(CORRECTIONS))
    with v2():
        counts: dict[str, int] = freeze.audit()
    assert manifest["audit"] == counts
    return counts


if __name__ == "__main__":
    if sys.argv[1:] == ["seal"]:
        assert __debug__ and not (ROOT / MANIFEST).exists()
        freeze.validate()
        derive()
        compare()
        render()
        with v2():
            audit = freeze.audit()
        freeze.save(
            MANIFEST,
            dict(
                version=2,
                held_out="not_run",
                base=dict(manifest="freeze.json", sha256=sha("freeze.json")),
                corrections=CORRECTIONS,
                files=hashes(),
                audit=audit,
            ),
        )
    print("v1", raw("freeze.json")["audit"])
    print("v2", validate())
