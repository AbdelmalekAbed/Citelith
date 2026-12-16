"""Group-first, novelty-aware scoring on literal frozen evidence ranges."""

from collections import Counter, defaultdict
from math import log2
from random import Random
from statistics import mean
from typing import Any

Row = dict[str, Any]
MODES = ("lexical", "semantic", "hybrid")
SEED = 320016
DRAWS = 4000


def contains(hit: Row, span: Row) -> bool:
    return bool(
        hit["document"] == span["document"]
        and hit["start"] <= span["start"] < span["end"] <= hit["end"]
    )


def score(gold: Row, record: Row) -> Row:
    hits = record["hits"]
    assert len(hits) <= 5 and (record["status"] == "ok" or not hits)
    groups = gold["groups"]
    seen: set[int] = set()
    depths: list[Row] = []
    distinct = set()
    for i, h in enumerate(hits):
        matched = {j for j, g in enumerate(groups) if any(contains(h, s) for s in g)}
        near = any(contains(h, s) for s in gold["distractors"])
        overlap = any(
            h["document"] == p["document"] and h["start"] < p["end"] and p["start"] < h["end"]
            for p in hits[:i]
        )
        new = matched - seen
        depths.append(
            dict(
                rank=i + 1,
                groups=sorted(matched),
                new=sorted(new),
                near=near,
                overlap=overlap,
                grade=max((groups[j][0]["grade"] for j in matched), default=int(near)),
            )
        )
        seen.update(matched)
        distinct.add(h["document"])
    metrics: Row = dict(
        failure=int(record["status"] != "ok"),
        timeout=int(record["status"] == "timeout"),
        zero=int(record["status"] == "ok" and not hits),
        nonempty=int(bool(hits)),
        count=len(hits),
        diversity=len(distinct) / len(hits) if hits else 0,
        duplicates=sum(bool(x["groups"] and not x["new"]) for x in depths),
        overlaps=sum(x["overlap"] for x in depths),
        distractor=int(any(x["near"] for x in depths)),
        distractor_passages=sum(x["near"] for x in depths),
    )
    if groups:

        def gain(j: int) -> float:
            return float(2 ** groups[j][0]["grade"] - 1)

        # Freeze validator rejects separate groups reachable in the same production chunk.
        ideal = sum(
            v / log2(i + 2)
            for i, v in enumerate(sorted((gain(j) for j in range(len(groups))), reverse=True)[:5])
        )
        dcg = sum(sum(gain(j) for j in x["new"]) / log2(x["rank"] + 1) for x in depths)
        for k in (1, 3, 5):
            metrics[f"recall{k}"] = sum(len(x["new"]) for x in depths[:k]) / len(groups)
        metrics.update(
            precision5=sum(bool(x["new"]) for x in depths) / 5,
            mrr5=next((1 / x["rank"] for x in depths if x["new"]), 0),
            ndcg5=dcg / ideal,
            hit5=int(bool(seen)),
            complete5=int(len(seen) == len(groups)),
            mean_coverage5=len(seen) / len(groups),
            covered=len(seen),
            required=len(groups),
        )
    return dict(ranks=depths, metrics=metrics)


def percentile(xs: list[float], p: float) -> float:
    ordered = sorted(xs)
    pos = p * (len(xs) - 1)
    i = int(pos)
    return ordered[i] + (pos - i) * (ordered[min(i + 1, len(xs) - 1)] - ordered[i])


def distribution(xs: list[float]) -> Row:
    return (
        dict(
            n=len(xs),
            p50=percentile(xs, 0.5),
            p95=percentile(xs, 0.95),
            maximum=max(xs),
            minimum=min(xs),
        )
        if xs
        else {"n": 0}
    )


def bootstrap(pairs: list[tuple[str, float, float]], draws: int = DRAWS) -> Row:
    """Resample whole families, using the same draw for both systems."""
    values: dict[str, list[float]] = defaultdict(list)
    for family, a, b in pairs:
        values[family].append(a - b)
    keys = sorted(values)
    point = mean(a - b for _, a, b in pairs)
    result: Row = dict(delta=point, families=len(keys), n=len(pairs))
    if len(keys) < 2:
        return result
    rng = Random(SEED)
    totals = [(sum(values[k]), len(values[k])) for k in keys]
    samples = []
    for _ in range(draws):
        sample = rng.choices(totals, k=len(keys))
        samples.append(sum(s for s, _ in sample) / sum(n for _, n in sample))
    return {**result, "ci95": [percentile(samples, 0.025), percentile(samples, 0.975)]}


def strata(q: Row, g: Row, docs: Row) -> list[str]:
    spans = [s for group in g["groups"] for s in group] + g["distractors"]
    formats = {docs[s["document"]]["format"] for s in spans}
    zones = {
        ("start", "middle", "end")[
            int(3 * (s["start"] + s["end"]) / (2 * len(docs[s["document"]]["text"])))
        ]
        for s in spans
    }
    return [
        "all",
        q["language"],
        q["tags"][0],
        q["category"],
        "multi_group" if len(g["groups"]) > 1 else "single_group" if g["groups"] else "no_gold",
        *sorted(formats),
        *sorted(zones),
    ]


def summarize(rows: list[Row], qs: Row, gold: Row, docs: Row) -> Row:
    assert Counter((r["id"], r["mode"]) for r in rows) == Counter((i, m) for i in qs for m in MODES)
    buckets: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        q = qs[r["id"]]
        g = gold[q["id"]]
        r.update(score(g, r))
        prefix = "supported" if g["groups"] else "unsupported"
        for key in strata(q, g, docs):
            buckets[prefix + "/" + key].append(r)
    result: Row = {}
    for key, subset in buckets.items():
        table = {m: {r["id"]: r["metrics"] for r in subset if r["mode"] == m} for m in MODES}
        comparisons: Row = {}
        summary: Row = {}
        for m, data in table.items():
            totals = {k: sum(v[k] for v in data.values()) for k in next(iter(data.values()))}
            n = len(data)
            summary[m] = dict(
                n=n,
                sums=totals,
                means={k: v / n for k, v in totals.items()},
                redundancy=totals["duplicates"] / totals["count"] if totals["count"] else None,
                overlap=totals["overlaps"] / totals["count"] if totals["count"] else None,
            )
            if key.startswith("supported/"):
                summary[m]["precision_counts"] = {
                    "novel_hits": round(totals["precision5"] * 5),
                    "slots": n * 5,
                }
            if key == "unsupported/all":
                scores = [h["score"] for r in subset if r["mode"] == m for h in r["hits"]]
                summary[m]["scores"] = distribution(scores)
            if key.endswith("/all") or key in ("supported/multi_group", "supported/single_group"):
                for baseline in (None, *MODES[: MODES.index(m)]):
                    name = m if not baseline else m + "-" + baseline
                    comparisons[name] = {
                        k: bootstrap(
                            [
                                (qs[i]["family"], v[k], table[baseline][i][k] if baseline else 0.0)
                                for i, v in data.items()
                            ]
                        )
                        for k in totals
                        if k not in ("covered", "required", "mean_coverage5")
                    }
        result[key] = dict(methods=summary, intervals=comparisons)
    return result
