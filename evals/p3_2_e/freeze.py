"""Catalog audit and offline freeze. This module cannot send a query."""

import hashlib
import json
import re
import sys
from collections import Counter
from difflib import SequenceMatcher
from itertools import combinations, product
from pathlib import Path
from typing import Any

from evidoc.embeddings.profile import ARTIFACTS, PROFILE, REVISION
from evidoc.indexing.locators import intersections
from evidoc.indexing.profile import CONFIG, POLICY
from evidoc.indexing.retrieval import LEXICAL_PROFILE, Fusion
from metrics import DRAWS, SEED, Row, contains

ROOT = Path(__file__).resolve().parent
DEV = {"vellum", "jonc", "brine", "tissel", "orbit"}
TEST = {"dune", "sedge", "luciole", "spool", "givre"}
CONFIGURATION = dict(
    k=5,
    model=PROFILE,
    revision=REVISION,
    artifacts=ARTIFACTS,
    lexical=LEXICAL_PROFILE,
    chunk_policy=POLICY.decode(),
    index_sha=CONFIG,
    fusion=vars(Fusion()),
    distance="exact cosine",
    threshold=None,
    seed=SEED,
    draws=DRAWS,
    threads=8,
    latency_rounds=2,
)
ENGINE = [
    "indexing/" + f + ".py"
    for f in ["search", "citations", "chunking", "profile", "retrieval", "locators", "service"]
] + ["embeddings/profile.py", "api/indexing.py", "extraction/service.py"]


def read(name: str) -> Any:
    return json.loads((ROOT / name).read_bytes())


def save(name: str, value: Any) -> None:
    with (ROOT / name).open("x") as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.write("\n")


def verify_span(s: Row, d: Row) -> None:
    a, b = s["start"], s["end"]
    assert type(a) is int and type(b) is int and 0 <= a < b <= len(d["text"])
    assert d["text"][a:b] == s["text"] and s["text"].strip()
    assert s["locations"] and intersections(d["span"], a, b) == s["locations"]
    assert any(c["start"] <= a < b <= c["end"] for c in d["chunks"])


def norm(s: str) -> str:
    return " ".join(re.findall(r"[^\W\d_]+", s.casefold()))


def separate(a: Row, b: Row) -> None:
    assert a["family"] != b["family"]
    assert SequenceMatcher(None, norm(a["query"]), norm(b["query"])).ratio() < 0.83


def audit() -> Row:
    docs = read("canonical.json")
    qs = read("questions.json")
    parts = read("partitions.json")
    labels = read("annotations.json")
    assert len(qs) == 80 and set(labels) == set(parts) == {q["id"] for q in qs} == {
        f"Q{i:02}" for i in range(1, 81)
    }
    assert len({norm(q["query"]) for q in qs}) == 80
    inventory = read("inventory.json")
    assert len(inventory) == len(docs) == 30 and set(docs) == {d["id"] for d in inventory}
    counts: Counter[str] = Counter()
    shingles: dict[str, set[tuple[str, ...]]] = {}
    for entry in inventory:
        d = docs[entry["id"]]
        assert all(d[k] == v for k, v in entry.items())
        assert d["path"] == f"sources/{d['id']}.{d['format']}"
        assert d["sha256"] == hashlib.sha256(d["text"].encode()).hexdigest()
        words = norm(d["text"]).split()
        shingles[d["id"]] = {tuple(words[i : i + 7]) for i in range(len(words) - 6)}
        assert d["chunks"] == [
            dict(ordinal=i + 1, start=a, end=min(a + 1000, len(d["text"])))
            for i, a in enumerate(range(0, len(d["text"]), 850))
            if a == 0 or a + 150 < len(d["text"])
        ]
        counts["documents"] += 1
        counts["chunks"] += len(d["chunks"])
        counts["multi_chunk"] += int(len(d["chunks"]) > 1)
        counts["five_plus"] += int(len(d["chunks"]) >= 5)
    assert counts["multi_chunk"] >= 20 and counts["five_plus"] >= 10
    for a, b in combinations(docs, 2):
        if docs[a]["split"] != docs[b]["split"]:
            assert not shingles[a] & shingles[b], (a, b)
    for split, families, foreign in [("development", DEV, TEST), ("held_out", TEST, DEV)]:
        group = [q for q in qs if parts[q["id"]] == split]
        corpus = [d for d in docs.values() if d["split"] == split]
        assert len(corpus) == 15 and {d["format"] for d in corpus} == {"txt", "md", "pdf", "docx"}
        assert {d["family"] for d in corpus} == {q["family"] for q in group} == families
        assert Counter(q["language"] for q in group) == {"en": 20, "fr": 20}
        assert Counter(q["category"] for q in group) == dict(
            direct=8, paraphrase=6, identifier=5, numeric_date=5, multi=5, conflict=3, unsupported=8
        )
        for s in [q["query"] for q in group] + [d["text"] for d in corpus]:
            assert not foreign.intersection(norm(s).split())
        for q in group:
            g = labels[q["id"]]
            assert g["rationale"].strip() and len(q["query"]) <= 256 and q["tags"]
            multi = q["category"] in ("multi", "conflict")
            missing = q["category"] == "unsupported"
            assert len(g["groups"]) == (0 if missing else 2 if multi else 1)
            assert g["expected"] == (
                "insufficient"
                if missing
                else "conflicting"
                if q["category"] == "conflict"
                else "sufficient"
            )
            assert not missing or g["distractors"]
            assert all(g["groups"])
            if q["category"] == "conflict":
                assert len({x[0]["document"] for x in g["groups"]}) == 2
            for j, spans in enumerate([*g["groups"], g["distractors"]]):
                for s in spans:
                    d = docs[s["document"]]
                    assert d in corpus and d["family"] == q["family"]
                    assert q["tags"][0] == q["language"] + "-" + d["language"]
                    verify_span(s, d)
                    assert s["grade"] == (1 if j == len(g["groups"]) else 2 if multi else 3)
                    counts["context_spans" if s["grade"] == 1 else "gold_spans"] += 1
            for d in corpus:
                for c in d["chunks"]:
                    assert (
                        sum(
                            any(contains(dict(**c, document=d["id"]), s) for s in alts)
                            for alts in g["groups"]
                        )
                        <= 1
                    )
        for direction in ("en-fr", "fr-en"):
            assert sum(q["tags"][0] == direction for q in group) >= 4
    for a, b in product(qs[:40], qs[40:]):
        assert parts[a["id"]] == "development" and parts[b["id"]] == "held_out"
        separate(a, b)
    return dict(counts)


def hashes() -> Row:
    files = [
        ROOT / n
        for n in [
            "canonical.json",
            "inventory.json",
            "questions.json",
            "annotations.json",
            "partitions.json",
            "configuration.json",
            "metrics.py",
            "report.py",
            "test_metrics.py",
            "bench.py",
            "freeze.py",
            "annotation-review.md",
            "methodology.md",
        ]
    ]
    files += sorted((ROOT / "sources").iterdir())
    files += [ROOT / "../../backend/src/evidoc" / f for f in ENGINE]
    return {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}


def validate() -> None:
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    frozen = read("freeze.json")
    assert frozen["files"] == hashes()
    assert read("configuration.json") == json.loads(json.dumps(CONFIGURATION))
    assert frozen["audit"] == audit()


def review() -> None:
    counts = audit()
    docs = read("canonical.json")
    rows = [
        "# Evidoc · P3.2-E · Annotation review v1",
        f"Production inventory and validation passed: {counts}.",
        "Synthetic sources only. No held-out requests. Each partition has 40 cases "
        "in five independent families, with 20 queries per language. Review meaning, "
        "completeness, alternatives, ambiguity and leakage before authorizing any "
        "held-out run.",
        "Offsets count Unicode code points [start,end), including line breaks. JSON "
        "strings preserve embedded newlines. Groups are required together. Spans "
        "within one group are alternatives. Grades: 3 sufficient alone, 2 required "
        "component, 1 related only, 0 unlabelled. Grade 1 never earns answer credit. "
        "Source text follows the questions.",
    ]
    for q in read("questions.json"):
        i = q["id"]
        g = read("annotations.json")[i]
        rows.extend(
            [
                f"## {i} · {read('partitions.json')[i]} · {q['family']} "
                f"· {q['language']} · {q['category']} · {', '.join(q['tags'])}",
                q["query"],
                g["expected"] + " — " + g["rationale"],
            ]
        )
        for j, spans in enumerate([*g["groups"], g["distractors"]]):
            for s in spans:
                label = f"Group {j + 1}" if s["grade"] > 1 else "Distractor"
                rows.append(
                    f"**{label}** · {s['document']} · [{s['start']},{s['end']}) "
                    f"· grade {s['grade']}\n\n```json\n"
                    + json.dumps([s["text"], s["locations"]], ensure_ascii=False)
                    + "\n```"
                )
    for d in docs.values():
        rows.extend(
            [
                f"## {d['id']} · {d['split']} · {d['language']} · {d['format']}",
                f"{len(d['text'])} code points · {len(d['chunks'])} chunks · SHA-256 {d['sha256']}",
                "```text\n" + d["text"] + "\n```",
            ]
        )
    (ROOT / "annotation-review.md").write_text("\n\n".join(rows) + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["seal"]:
        assert __debug__ and not (ROOT / "freeze.json").exists()
        review()
        save("configuration.json", CONFIGURATION)
        save("freeze.json", dict(version=1, held_out="not_run", files=hashes(), audit=audit()))
    validate()
    print(read("freeze.json")["audit"])
