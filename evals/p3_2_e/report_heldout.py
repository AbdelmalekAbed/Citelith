"""Held-out estimates, development comparison, ranking equality and SVGs from recorded journals.

Reuses the frozen metrics and chart code unchanged. Refuses incomplete or mismatched journals and
writes only exposure.json in that case. Sends no request and needs no database.
"""

import json
import sys
from pathlib import Path
from typing import Any

import report
from heldout import ANNOTATIONS, IDS, MANIFEST_SHA256, QUESTIONS, exposure, read, select
from metrics import MODES, Row, bootstrap, distribution, summarize

ROOT = Path(__file__).resolve().parent
DEVELOPMENT = ROOT / "development"
METRICS = report.METRICS
HEADLINE = ["recall1", "recall3", "recall5", "precision5", "mrr5", "ndcg5", "hit5", "complete5"]


def lines(path: Path) -> list[Row]:
    return [json.loads(x) for x in path.read_text().splitlines()]


def save(path: Path, data: Any) -> None:
    with path.open("x") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def chart(path: Path, *args: Any, **kwargs: Any) -> None:
    """Render with the frozen chart, then relabel its two fixed development strings."""
    report.chart(path, *args, **kwargs)
    svg = path.read_text()
    for old, new in [
        ("Development · ", "Held-out · "),
        ("DEVELOPMENT ONLY", "HELD-OUT Q41–80 · CR-01 v2"),
    ]:
        assert svg.count(old) == 1
        svg = svg.replace(old, new)
    path.write_text(svg)


def keyed(hits: list[Row]) -> list[tuple[str, int, int]]:
    return [(h["document"], h["start"], h["end"]) for h in hits]


def equality(rows: list[Row]) -> Row:
    by = {(r["id"], r["mode"]): r for r in rows}
    out: Row = {}
    for a, b in [("semantic", "hybrid"), ("lexical", "hybrid"), ("lexical", "semantic")]:
        same_order = [i for i in IDS if keyed(by[i, a]["hits"]) == keyed(by[i, b]["hits"])]
        same_set = [i for i in IDS if set(keyed(by[i, a]["hits"])) == set(keyed(by[i, b]["hits"]))]
        out[a + "=" + b] = dict(
            identical_ordered_top5=len(same_order),
            identical_set_top5=len(same_set),
            differing=[i for i in IDS if i not in same_order],
        )
    lexical = {i: len(by[i, "lexical"]["hits"]) for i in IDS}
    out["lexical_nonempty"] = sorted(i for i, n in lexical.items() if n)
    out["lexical_hits"] = sum(lexical.values())
    # Hybrid fuses ten candidates per channel by reciprocal rank (constant 60). With no lexical
    # candidate the fused order is the dense order, so Hybrid reproduces Semantic exactly.
    out["hybrid_equals_semantic_when_lexical_empty"] = all(
        keyed(by[i, "hybrid"]["hits"]) == keyed(by[i, "semantic"]["hits"])
        for i, n in lexical.items()
        if n == 0
    )
    return out


def generate(out: Path) -> None:
    from freeze_v2 import validate

    validate()
    import hashlib

    assert hashlib.sha256((ROOT / "freeze-v2.json").read_bytes()).hexdigest() == MANIFEST_SHA256
    assert (out / "EXPOSED").exists()
    exposed = exposure(out)
    complete = (
        not (out / "ABORTED").exists()
        and exposed["quality"]["intents"] == exposed["quality"]["results"] == 120
        and exposed["timing"]["intents"] == exposed["timing"]["results"] == 240
    )
    save(out / "exposure.json", dict(complete=complete, **exposed))
    if not complete:
        raise SystemExit("Incomplete held-out journals: exposure.json written, no metrics")
    labels = read(ANNOTATIONS)
    docs = read("canonical.json")
    selection = select(read(QUESTIONS), labels, read("partitions.json"), docs)
    qs = {q["id"]: q for q in selection["questions"]}
    rows = lines(out / "quality.jsonl")
    assert [r["seq"] for r in rows] == list(range(120))
    assert [(r["id"], r["mode"]) for r in rows] == [
        (q, MODES[(i + j) % 3]) for i, q in enumerate(IDS) for j in range(3)
    ]
    stats = summarize(rows, qs, labels, docs)
    timing = lines(out / "timing.jsonl")
    assert len(timing) == 240 and {(x["id"], x["mode"], x["cycle"]) for x in timing} == {
        (i, m, c) for i in qs for m in MODES for c in (1, 2)
    }
    latency: Row = {}
    for mode in MODES:
        entries = [t for t in timing if t["mode"] == mode]
        latency[mode] = dict(
            **distribution([x["ms"] for x in entries]),
            failures=sum(x["status"] != "ok" for x in entries),
            timeouts=sum(x["status"] == "timeout" for x in entries),
            first_quality_ms=next(x["ms"] for x in rows if x["mode"] == mode),
        )
    save(out / "latency.json", latency)
    save(out / "scored.json", rows)
    aligned = {(r["id"], r["mode"]): r["metrics"] for r in rows}
    paired = {
        i: {
            m + "-" + b: {k: v - aligned[i, b][k] for k, v in aligned[i, m].items()}
            for m in MODES
            for b in MODES[: MODES.index(m)]
        }
        for i in qs
    }
    save(out / "paired.json", paired)
    figs = out / "charts"
    figs.mkdir()
    caption = "Supported queries · 95% family bootstrap intervals · 4,000 draws · held-out"

    def slice_rows(key: str, k: str) -> tuple[int, list[tuple[float, list[float]]]]:
        sub = stats["supported/" + key]
        points = []
        for m in MODES:
            chosen = [
                r
                for r in rows
                if r["mode"] == m
                and labels[r["id"]]["groups"]
                and (
                    key == "all"
                    or key
                    in [
                        qs[r["id"]]["language"],
                        qs[r["id"]]["category"],
                        qs[r["id"]]["tags"][0],
                        "multi_group" if len(labels[r["id"]]["groups"]) > 1 else "single_group",
                    ]
                )
            ]
            result = bootstrap([(qs[r["id"]]["family"], r["metrics"][k], 0.0) for r in chosen])
            sub["intervals"].setdefault(m, {})[k] = result
            assert len(chosen) == sub["methods"][m]["n"]
            points.append((result["delta"], result.get("ci95", [])))
        return sub["methods"]["lexical"]["n"], points

    def draw(name: str, title: str, groups: list[tuple[str, str, str]]) -> None:
        table = [(label, *slice_rows(key, k)) for label, key, k in groups]
        chart(figs / (name + ".svg"), title, table, caption, curve=name == "recall")

    names = ["Recall@5", "Precision@5", "MRR@5", "nDCG@5", "Hit rate@5"]
    draw(
        "comparison",
        "Ranking and passage retrieval",
        [(s, "all", k) for s, k in zip(names, METRICS[2:7], strict=True)],
    )
    draw(
        "recall",
        "Recall as more ranks are included",
        [(f"Top {i}", "all", f"recall{i}") for i in (1, 3, 5)],
    )
    draw(
        "category",
        "Mean group recall at five by question type",
        [
            (k.title().replace("_", " / "), k, "recall5")
            for k in ("direct", "paraphrase", "identifier", "numeric_date", "multi", "conflict")
        ],
    )
    draw(
        "language",
        "Mean group recall at five by query language",
        [("English", "en", "recall5"), ("French", "fr", "recall5")],
    )
    draw(
        "direction",
        "Mean group recall at five by query → source direction",
        [
            (d.upper().replace("-", " → "), d, "recall5")
            for d in ("en-en", "fr-fr", "en-fr", "fr-en")
        ],
    )
    draw(
        "coverage",
        "Complete evidence at five",
        [
            ("All", "all", "complete5"),
            ("One group", "single_group", "complete5"),
            ("Two groups", "multi_group", "complete5"),
        ],
    )
    chart(
        figs / "latency.svg",
        "Warm retrieval latency in milliseconds",
        [(k, 80, [(latency[m][k], []) for m in MODES]) for k in ("p50", "p95", "maximum")],
        "Two timed rounds per query · serial authenticated ASGI calls · no network hop",
        max(latency[m]["maximum"] for m in MODES) * 1.04,
    )
    save(out / "summary.json", stats)

    development = json.loads((DEVELOPMENT / "summary.json").read_text())
    comparison: Row = {}
    for key in sorted(set(stats) | set(development)):
        comparison[key] = {}
        for m in MODES:
            entry: Row = {}
            for split, source in (("development", development), ("held_out", stats)):
                if key not in source:
                    entry[split] = None
                    continue
                data = source[key]["methods"][m]
                ci = source[key]["intervals"].get(m, {})
                entry[split] = dict(
                    n=data["n"],
                    means=data["means"],
                    sums=data["sums"],
                    ci95={k: ci[k].get("ci95") for k in ci},
                    scores=data.get("scores"),
                )
            comparison[key][m] = entry
    save(out / "comparison.json", comparison)
    chart(
        figs / "development-vs-held-out.svg",
        "Development versus held-out, supported queries",
        [
            (
                f"{label} · {split[:3]}",
                (development if split == "development" else stats)["supported/all"]["methods"][
                    "lexical"
                ]["n"],
                [
                    (
                        (development if split == "development" else stats)["supported/all"][
                            "intervals"
                        ][m][k]["delta"],
                        (development if split == "development" else stats)["supported/all"][
                            "intervals"
                        ][m][k].get("ci95", []),
                    )
                    for m in MODES
                ],
            )
            for label, k in [("R@5", "recall5"), ("MRR", "mrr5"), ("Complete", "complete5")]
            for split in ("development", "held_out")
        ],
        "Rows alternate dev / hel(d-out) · 95% family bootstrap intervals · separate populations",
    )
    save(out / "equality.json", equality(rows))

    by = {(r["id"], r["mode"]): r for r in rows}
    errors = [
        "# Held-out per-question outcomes · Q41–80",
        "",
        "Generated from scored.json. `doc#ordinal` identifies a production window. R5 is group "
        "recall at five; `first` is the first rank adding a group (— if none). No interpretation.",
        "",
        "| Q | Lang | Dir | Category | Groups | Mode | R5 | Complete | First | Top five |",
        "|---|---|---|---|---:|---|---:|---:|---:|---|",
    ]
    for i in IDS:
        q = qs[i]
        for m in MODES:
            r = by[i, m]
            met = r["metrics"]
            first = next((x["rank"] for x in r["ranks"] if x["new"]), None)
            top = ", ".join(
                f"{h['document']}#{h['ordinal']}"
                + ("*" if x["new"] else "")
                + ("†" if x["near"] else "")
                for h, x in zip(r["hits"], r["ranks"], strict=True)
            )
            errors.append(
                f"| {i} | {q['language']} | {q['tags'][0]} | {q['category']} | "
                f"{len(labels[i]['groups'])} | {m} | "
                + (f"{met['recall5']:.2f} | {met['complete5']}" if labels[i]["groups"] else "— | —")
                + f" | {first or '—'} | {top or '(empty)'} |"
            )
    errors += ["", "`*` adds a new required group. `†` contains a named distractor interval."]
    (out / "per-question.md").write_text("\n".join(errors) + "\n")

    table = [
        "# Held-out results by stratum · Q41–80 · CR-01 v2",
        "",
        "All rates below are macro means. Format and position slices can overlap. "
        "See summary.json for sums, denominators and uncertainty.",
        "",
        "| Stratum | Mode | n | R1 | R3 | R5 | P5 | MRR | nDCG | Hit | Complete "
        "| Diversity | Repeated / hits | Empty | Failed | Timeouts | Near cases |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for key in sorted(stats):
        for mode, data in stats[key]["methods"].items():
            totals = data["sums"]
            vals = [
                f"{data['means'][k]:.3f}" if k in totals else "—"
                for k in METRICS
                if k != "mean_coverage5"
            ]
            table.append(
                "| "
                + " | ".join(
                    [
                        key,
                        mode,
                        str(data["n"]),
                        *vals,
                        f"{totals['duplicates']} / {totals['count']}",
                        *[str(totals[k]) for k in ("zero", "failure", "timeout", "distractor")],
                    ]
                )
                + " |"
            )
    (out / "strata.md").write_text("\n".join(table) + "\n")


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    generate(Path(sys.argv[1]))
