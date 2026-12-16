"""Compute development estimates, uncertainty and accessible SVGs from recorded requests."""

import json
import sys
from html import escape
from pathlib import Path

from freeze import read, validate
from metrics import MODES, Row, bootstrap, distribution, summarize

COLORS = ["#174977", "#00745e", "#9e4714"]
METRICS = [
    "recall1",
    "recall3",
    "recall5",
    "precision5",
    "mrr5",
    "ndcg5",
    "hit5",
    "complete5",
    "mean_coverage5",
    "diversity",
]


def save(path: Path, data: Row | list[Row]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def chart(
    path: Path,
    title: str,
    rows: list[tuple[str, int, list[tuple[float, list[float]]]]],
    label: str,
    scale: float = 1.0,
    curve: bool = False,
) -> None:
    height = 160 + len(rows) * 121
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}"'
        ' role="img" aria-labelledby="t d">',
        f'<title id="t">Development · {escape(title)}</title>',
        f'<desc id="d">{escape(label)}</desc>',
        '<rect width="100%" height="100%" fill="#fafbf9"/>',
        '<g font-family="system-ui,sans-serif" fill="#152e42">',
    ]

    def text(
        x: float, y: float, message: str, size: int = 15, weight: int = 400, color: str = "#152e42"
    ) -> None:
        svg.append(
            f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}"'
            f' fill="{color}">{escape(message)}</text>'
        )

    text(25, 27, "EVIDOC     /     DEVELOPMENT ONLY     /     P3.2-E", 13, 700, "#00745e")
    text(25, 62, title, 26, 700)
    text(25, 89, label, 14)

    def line(x1: float, y1: float, x2: float, y2: float, color: str, width: int = 1) -> None:
        svg.append(
            f'<path d="M{x1} {y1} L{x2} {y2}" stroke="{color}" stroke-width="{width}" fill="none"/>'
        )

    for tick in range(5):
        x = 259 + tick * 96
        line(x, 127, x, height - 28, "#ccd7db")
        text(x - 5, 119, f"{tick * scale / 4:.2f}", 12)
    for i, (name, n, points) in enumerate(rows):
        top = 148 + i * 121
        text(25, top + 17, name, 16, 650)
        text(25, top + 42, f"n = {n}", 14)
        for j, (v, ci) in enumerate(points):
            y = top + 31 * j

            def pos(val: float) -> float:
                return 259 + 384 * val / scale

            text(151, y + 5, MODES[j].title(), 14, 600, COLORS[j])
            if curve:
                if i:
                    line(pos(rows[i - 1][2][j][0]), y - 121, pos(v), y, COLORS[j], 2)
            else:
                line(259, y, pos(v), y, COLORS[j], 10)
            if ci:
                line(pos(ci[0]), y, pos(ci[1]), y, "#162835", 2)
                for limit in ci:
                    line(pos(limit), y - 5, pos(limit), y + 5, "#162835", 2)
            svg.append(f'<circle cx="{pos(v)}" cy="{y}" r="5" fill="{COLORS[j]}" stroke="white"/>')
            text(661, y + 5, f"{v:.3f}" + (f"  [{ci[0]:.3f}, {ci[1]:.3f}]" if ci else ""), 14, 550)
        line(22, top + 89, 878, top + 89, "#dde5e6")
    svg.append("</g></svg>")
    path.write_text("\n".join(svg) + "\n")


def generate(out: Path) -> None:
    validate()
    qs = {
        q["id"]: q
        for q in read("questions.json")
        if read("partitions.json")[q["id"]] == "development"
    }
    labels = read("annotations.json")
    rows = [json.loads(line) for line in (out / "quality.jsonl").read_text().splitlines()]
    stats = summarize(rows, qs, labels, read("canonical.json"))
    timing = [json.loads(line) for line in (out / "timing.jsonl").read_text().splitlines()]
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
            m + "-" + baseline: {k: v - aligned[i, baseline][k] for k, v in aligned[i, m].items()}
            for m in MODES
            for baseline in MODES[: MODES.index(m)]
        }
        for i in qs
    }
    save(out / "paired.json", paired)
    figs = out / "charts"
    figs.mkdir(exist_ok=True)

    def draw(name: str, title: str, groups: list[tuple[str, str, str]]) -> None:
        table = []
        for label, key, k in groups:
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
                            "multi_group" if len(labels[r["id"]]["groups"]) > 1 else "single_group",
                        ]
                    )
                ]
                sample = [(qs[r["id"]]["family"], r["metrics"][k], 0.0) for r in chosen]
                result = bootstrap(sample)
                sub["intervals"].setdefault(m, {})[k] = result
                assert len(sample) == sub["methods"][m]["n"]
                points.append((result["delta"], result.get("ci95", [])))
            table.append((label, sub["methods"]["lexical"]["n"], points))
        chart(
            figs / (name + ".svg"),
            title,
            table,
            "Supported queries · 95% family bootstrap intervals · 4,000 draws · development",
            curve=name == "recall",
        )

    draw(
        "comparison",
        "Ranking and passage retrieval",
        [
            (s, "all", k)
            for s, k in zip(
                ["Recall@5", "Precision@5", "MRR@5", "nDCG@5", "Hit rate@5"],
                METRICS[2:7],
                strict=True,
            )
        ],
    )
    draw(
        "recall",
        "Recall as more ranks are included",
        [(f"Top {i}", "all", "recall" + str(i)) for i in (1, 3, 5)],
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
    table = [
        "# Development results by stratum",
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
    generate(Path(sys.argv[1]))
