"""Baseline (checkpoint 3da7068) versus P3.3b candidate on development Q01–Q40 only.

The script reads recorded outputs of the frozen P3.2-E report and sends no request. Its
acceptance criteria were fixed by the P3.3b authorization before the candidate was measured.
"""

import json
import sys
from pathlib import Path
from typing import Any

Row = dict[str, Any]
MODES = ("lexical", "semantic", "hybrid")
QUALITY = ("recall1", "recall3", "recall5", "mrr5", "ndcg5", "precision5", "complete5")
UNSUPPORTED = ("zero", "nonempty", "count", "distractor", "distractor_passages")
DEVELOPMENT = [f"Q{i:02}" for i in range(1, 41)]


def load(directory: Path) -> Row:
    scored = json.loads((directory / "scored.json").read_text())
    assert sorted({r["id"] for r in scored}) == DEVELOPMENT and len(scored) == 120
    return dict(
        summary=json.loads((directory / "summary.json").read_text()),
        latency=json.loads((directory / "latency.json").read_text()),
        cold=json.loads((directory / "cold.json").read_text()),
        denials=json.loads((directory / "denials.json").read_text()),
        navigation=len(json.loads((directory / "navigation.json").read_text())),
        scored={(r["id"], r["mode"]): r for r in scored},
    )


def ranking(record: Row) -> list[tuple[object, ...]]:
    return [(h["document"], h["start"], h["end"], h["ordinal"], h["score"]) for h in record["hits"]]


def passages(record: Row) -> list[tuple[object, ...]]:
    return [(h["document"], h["start"], h["end"]) for h in record["hits"]]


def main(baseline_dir: Path, candidate_dir: Path, output: Path) -> None:
    base, cand = load(baseline_dir), load(candidate_dir)
    supported = [i for i in DEVELOPMENT if base["scored"][i, "lexical"]["metrics"].get("required")]
    aggregate: Row = {}
    for mode in MODES:
        b = base["summary"]["supported/all"]["methods"][mode]
        c = cand["summary"]["supported/all"]["methods"][mode]
        ub = base["summary"]["unsupported/all"]["methods"][mode]
        uc = cand["summary"]["unsupported/all"]["methods"][mode]
        aggregate[mode] = dict(
            supported_n=b["n"],
            unsupported_n=ub["n"],
            quality={
                k: dict(baseline=b["means"][k], candidate=c["means"][k]) for k in (*QUALITY, "zero")
            },
            complete_coverage=dict(
                baseline=b["sums"]["complete5"], candidate=c["sums"]["complete5"], n=b["n"]
            ),
            micro_coverage=dict(
                baseline=[b["sums"]["covered"], b["sums"]["required"]],
                candidate=[c["sums"]["covered"], c["sums"]["required"]],
            ),
            unsupported={
                k: dict(baseline=ub["sums"][k], candidate=uc["sums"][k]) for k in UNSUPPORTED
            },
            latency={
                k: dict(baseline=base["latency"][mode][k], candidate=cand["latency"][mode][k])
                for k in ("p50", "p95", "maximum", "failures", "timeouts", "n")
            },
        )
    per_query: Row = {}
    for mode in MODES:
        gains, losses, equal_rankings, changed = [], [], [], []
        for i in DEVELOPMENT:
            rb, rc = base["scored"][i, mode], cand["scored"][i, mode]
            if ranking(rb) == ranking(rc):
                equal_rankings.append(i)
            else:
                changed.append(i)
            if i not in supported:
                continue
            delta = {k: rc["metrics"][k] - rb["metrics"][k] for k in ("recall5", "mrr5", "ndcg5")}
            if any(v > 0 for v in delta.values()) and all(v >= 0 for v in delta.values()):
                gains.append(dict(id=i, **delta))
            elif any(v < 0 for v in delta.values()):
                losses.append(dict(id=i, **delta))
        per_query[mode] = dict(
            gains=gains, regressions=losses, identical_rankings=len(equal_rankings), changed=changed
        )
    strict_prefix = {}
    for i in DEVELOPMENT:
        rb, rc = base["scored"][i, "lexical"], cand["scored"][i, "lexical"]
        if rb["hits"]:
            strict_prefix[i] = ranking(rc)[: len(rb["hits"])] == ranking(rb)
    contribution = []
    for i in DEVELOPMENT:
        hybrid, semantic = cand["scored"][i, "hybrid"], cand["scored"][i, "semantic"]
        lexical = set(passages(cand["scored"][i, "lexical"]))
        new = [p for p in passages(hybrid) if p not in set(passages(semantic))]
        contribution.append(
            dict(
                id=i,
                hybrid_differs_from_semantic=passages(hybrid) != passages(semantic),
                lexical_only_hits_in_hybrid=len(new),
                from_lexical=sum(p in lexical for p in new),
                recall5_delta_vs_semantic=hybrid["metrics"]["recall5"]
                - semantic["metrics"]["recall5"]
                if i in supported
                else None,
            )
        )
    lex, hyb = aggregate["lexical"]["quality"], aggregate["hybrid"]
    criteria = dict(
        lexical_recall5_improves=lex["recall5"]["candidate"] > lex["recall5"]["baseline"],
        lexical_mrr5_improves=lex["mrr5"]["candidate"] > lex["mrr5"]["baseline"],
        strict_matches_retain_ordering=all(strict_prefix.values()) and bool(strict_prefix),
        hybrid_recall5_not_decreased=hyb["quality"]["recall5"]["candidate"]
        >= hyb["quality"]["recall5"]["baseline"],
        hybrid_complete_coverage_not_decreased=hyb["complete_coverage"]["candidate"]
        >= hyb["complete_coverage"]["baseline"],
        semantic_unchanged=per_query["semantic"]["identical_rankings"] == 40,
        no_new_timeouts=all(
            aggregate[m]["latency"]["timeouts"]["candidate"]
            <= aggregate[m]["latency"]["timeouts"]["baseline"]
            and aggregate[m]["latency"]["failures"]["candidate"]
            <= aggregate[m]["latency"]["failures"]["baseline"]
            for m in MODES
        )
        and all(cand["scored"][i, m]["status"] == "ok" for i in DEVELOPMENT for m in MODES),
        security_checks_unchanged=base["denials"].keys() == cand["denials"].keys()
        and cand["denials"]["remaining_denied_after_revocation"] > 0
        and cand["denials"]["after_deletion"] > 0,
    )
    result = dict(
        scope="development Q01–Q40 only; held-out Q41–Q80 not executed",
        baseline=str(baseline_dir),
        candidate=str(candidate_dir),
        supported_queries=len(supported),
        aggregate=aggregate,
        per_query=per_query,
        strict_prefix=dict(checked=len(strict_prefix), equal=sum(strict_prefix.values())),
        hybrid_contribution=dict(
            differs=sum(c["hybrid_differs_from_semantic"] for c in contribution),
            lexical_only_hits=sum(c["lexical_only_hits_in_hybrid"] for c in contribution),
            per_query=contribution,
        ),
        cold=dict(baseline=base["cold"], candidate=cand["cold"]),
        navigation_checks=dict(baseline=base["navigation"], candidate=cand["navigation"]),
        denials=dict(baseline=base["denials"], candidate=cand["denials"]),
        criteria=criteria,
        accepted=all(criteria.values()),
    )
    with output.open("x") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    print(json.dumps(dict(criteria=criteria, accepted=result["accepted"]), indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
