"""Synthetic-fixture tests for the held-out runner. No database, inference or network."""

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from heldout import (
    EXPECTED_CHUNKS,
    IDS,
    Journal,
    check_q68,
    exposure,
    require_held_out,
    select,
)
from metrics import MODES, score, summarize

Row = dict[str, Any]
HELD = ["dune", "sedge", "luciole", "spool", "givre"]
DEV = ["vellum", "jonc", "brine", "tissel", "orbit"]
FORMATS = ["txt", "md", "pdf", "docx"]


def span(document: str, start: int, end: int, grade: int) -> Row:
    return dict(document=document, start=start, end=end, grade=grade)


def fixture() -> tuple[list[Row], Row, Row, Row]:
    """Synthetic catalogue: 30 documents, held-out chunk total 44, 32/8 supported held-out."""
    canonical: Row = {}
    sizes = iter([3] * 14 + [2])  # 14×3 + 2 = 44 held-out chunks
    for split, families in (("held_out", HELD), ("development", DEV)):
        for f in families:
            for n, suffix in enumerate("abc"):
                ident = f"{f}-{suffix}"
                k = next(sizes) if split == "held_out" else 3
                canonical[ident] = dict(
                    id=ident,
                    family=f,
                    split=split,
                    format=FORMATS[(len(canonical) + n) % 4],
                    chunks=[
                        dict(ordinal=i + 1, start=850 * i, end=850 * i + 1000) for i in range(k)
                    ],
                    text="x" * 6000,
                )
    questions, partitions, annotations = [], {}, {}
    for i in range(1, 81):
        ident = f"Q{i:02}"
        held = i > 40
        family = (HELD if held else DEV)[((i - 1) % 40) // 8]
        unsupported = ((i - 1) % 40) % 5 == 1  # 8 per split; Q68 stays supported
        questions.append(
            dict(
                id=ident,
                query=f"synthetic {i}",
                language="en",
                category="direct",
                family=family,
                tags=["en-en"],
            )
        )
        partitions[ident] = "held_out" if held else "development"
        annotations[ident] = dict(
            groups=[] if unsupported else [[span(f"{family}-a", 10, 50, 3)]],
            distractors=[span(f"{family}-b", 10, 50, 1)] if unsupported else [],
        )
    annotations["Q68"]["groups"] = [[span("spool-a", 3415, 3524, 3)]]
    return questions, annotations, partitions, canonical


def test_selection_is_exactly_held_out() -> None:
    chosen = select(*fixture())
    assert [q["id"] for q in chosen["questions"]] == IDS == [f"Q{i}" for i in range(41, 81)]
    assert len(chosen["documents"]) == 15
    assert all(d["split"] == "held_out" for d in chosen["documents"].values())
    assert sum(len(d["chunks"]) for d in chosen["documents"].values()) == EXPECTED_CHUNKS == 44
    assert len(chosen["supported"]) == 32 and len(IDS) - len(chosen["supported"]) == 8


@pytest.mark.parametrize(
    "mutate",
    [
        lambda q, a, p, c: p.__setitem__("Q41", "development"),
        lambda q, a, p, c: p.__setitem__("Q40", "held_out"),
        lambda q, a, p, c: c["dune-a"].__setitem__("split", "development"),
        lambda q, a, p, c: c["dune-a"]["chunks"].pop(),
        lambda q, a, p, c: a["Q47"].__setitem__("groups", [[span("dune-a", 1, 9, 3)]]),
        lambda q, a, p, c: a["Q41"].__setitem__("groups", []),
        lambda q, a, p, c: a["Q43"]["groups"][0].append(span("vellum-a", 1, 9, 3)),
        lambda q, a, p, c: a["Q68"]["groups"][0].append(span("spool-b", 1439, 1461, 3)),
    ],
)
def test_selection_rejects_any_deviation(mutate: Any) -> None:
    data = copy.deepcopy(fixture())
    mutate(*data)
    with pytest.raises((AssertionError, KeyError, ValueError)):
        select(*data)


def test_development_question_is_refused_per_request() -> None:
    _, _, partitions, _ = fixture()
    require_held_out("Q41", partitions)
    for ident in ("Q01", "Q40", "Q81"):
        with pytest.raises(PermissionError):
            require_held_out(ident, partitions)


def test_q68_accepts_only_spool_a() -> None:
    _, annotations, _, _ = fixture()
    check_q68(annotations)
    gold = annotations["Q68"]

    def record(doc: str, a: int, b: int) -> Row:
        return dict(status="ok", hits=[dict(document=doc, start=a, end=b, score=0.9)])

    assert score(gold, record("spool-a", 3400, 4400))["metrics"]["recall5"] == 1
    assert score(gold, record("spool-b", 850, 1850))["metrics"]["recall5"] == 0
    # A window ending before the gold interval ends earns no credit.
    assert score(gold, record("spool-a", 2550, 3520))["metrics"]["recall5"] == 0
    annotations["Q68"]["groups"] = [[span("spool-b", 1439, 1461, 3)]]
    with pytest.raises(AssertionError):
        check_q68(annotations)


def test_novelty_scoring_and_failures_on_synthetic_records() -> None:
    gold = dict(groups=[[span("dune-a", 10, 50, 2)], [span("dune-b", 900, 950, 2)]], distractors=[])
    hits = [
        dict(document="dune-a", start=0, end=1000, score=1.0),
        dict(document="dune-a", start=0, end=1000, score=0.9),
        dict(document="dune-c", start=0, end=1000, score=0.8),
        dict(document="dune-b", start=850, end=1850, score=0.7),
    ]
    m = score(gold, dict(status="ok", hits=hits))["metrics"]
    assert (m["recall1"], m["recall3"], m["recall5"]) == (0.5, 0.5, 1.0)
    assert m["complete5"] == 1 and m["duplicates"] == 1 and m["precision5"] == 0.4
    failed = score(gold, dict(status="timeout", hits=[]))["metrics"]
    assert failed["failure"] == failed["timeout"] == 1 and failed["recall5"] == 0


def test_summary_requires_every_held_out_pair() -> None:
    questions, annotations, partitions, canonical = fixture()
    chosen = select(questions, annotations, partitions, canonical)
    qs = {q["id"]: q for q in chosen["questions"]}
    docs = {k: dict(v, text=v["text"]) for k, v in canonical.items()}
    rows = [dict(id=i, mode=m, status="ok", hits=[]) for i in qs for m in MODES]
    stats = summarize(copy.deepcopy(rows), qs, annotations, docs)
    assert stats["supported/all"]["methods"]["semantic"]["n"] == 32
    assert stats["unsupported/all"]["methods"]["hybrid"]["n"] == 8
    with pytest.raises(AssertionError):
        summarize(copy.deepcopy(rows[:-1]), qs, annotations, docs)
    with pytest.raises(AssertionError):
        summarize(copy.deepcopy(rows + rows[:1]), qs, annotations, docs)


def test_journal_is_exclusive_and_exposure_reports_unrecorded(tmp_path: Path) -> None:
    intents = Journal(tmp_path / "quality-intents.jsonl")
    results = Journal(tmp_path / "quality.jsonl")
    for seq, (i, m) in enumerate([("Q41", "lexical"), ("Q41", "semantic"), ("Q41", "hybrid")]):
        intents.write(dict(seq=seq, id=i, mode=m))
        if seq < 2:
            results.write(dict(seq=seq, id=i, mode=m, status="ok", hits=[]))
    intents.close()
    results.close()
    with pytest.raises(FileExistsError):
        Journal(tmp_path / "quality.jsonl")
    report = exposure(tmp_path)
    assert report["quality"]["intents"] == 3 and report["quality"]["results"] == 2
    assert report["quality"]["unrecorded"] == [dict(seq=2, id="Q41", mode="hybrid")]
    assert report["quality"]["exposed_questions"] == ["Q41"]
    assert report["timing"] == dict(intents=0, results=0, unrecorded=[], exposed_questions=[])
    (tmp_path / "quality.jsonl").write_text(
        json.dumps(dict(seq=0, id="Q42", mode="lexical")) + "\n"
    )
    with pytest.raises(AssertionError):
        exposure(tmp_path)
