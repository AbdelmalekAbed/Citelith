"""Reproduce selected lexical retrieval on frozen fictional families and actual PostgreSQL."""

import argparse
import asyncio
import hashlib
import json
import os
import statistics
import sys
import tempfile
from pathlib import Path
from time import perf_counter
from typing import Any, cast
from uuid import uuid4

from evidoc.indexing.metrics import measure
from evidoc.indexing.profile import CONFIG
from evidoc.indexing.search import SEARCH_SQL, search
from evidoc.workspaces.context import tenant_transaction
from measure_lexical_recovery import compare_rankings
from sqlalchemy import text

# Reuse only the existing guarded fixture lifecycle. No main account or document setup.
sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from tenant.conftest import tenant  # noqa: E402

ROOT = Path("evals/p2_3a")
MIME = {
    "txt": "text/plain",
    "md": "text/markdown",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


async def evaluate(destination: Path, *, compare: bool = False) -> None:
    freeze = json.loads((ROOT / "freeze.json").read_text())
    for filename, digest in freeze["files"].items():
        assert hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() == digest
    selected = json.loads((ROOT / "selected.json").read_text())
    assert (
        selected["strategy"],
        selected["configuration"],
        selected["grammar"],
        selected["ranker"],
    ) == ("fixed", "english", "plainto_tsquery", "ts_rank_cd")
    assert selected["selected_using"] == "development only"
    for flag in ("TENANT", "DOCUMENT"):
        os.environ["EVIDOC_RUN_" + flag + "_TESTS"] = "1"
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    tenant_state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-lexical-eval-") as directory:
        doc_fixture = documents.__wrapped__(tenant_state, Path(directory))  # type: ignore[attr-defined]
        state = next(doc_fixture)
        client_fixture = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(client_fixture)
        try:
            csrf = await headers(client, mime="application/json")
            names = {}
            bindings = {}
            counts = {}
            corpus = json.loads((ROOT / "corpus.json").read_text())
            for doc in corpus:
                space = 0 if doc["split"] == "development" else 2
                workspace = state.spaces[space]
                base = f"/api/v1/workspaces/{workspace}/documents"
                raw = (ROOT / doc["path"]).read_bytes()
                assert hashlib.sha256(raw).hexdigest() == doc["sha256"]
                response = await client.post(
                    base,
                    content=raw,
                    headers={
                        **csrf,
                        "Content-Type": MIME[doc["format"]],
                        "Upload-Filename": doc["id"] + "." + doc["format"],
                        "Idempotency-Key": str(uuid4()),
                    },
                )
                assert response.status_code == 201, (doc["id"], response.status_code)
                original = response.json()
                prefix = base + "/" + original["id"] + "/versions/" + original["version_id"]
                result = await client.post(
                    prefix + "/extraction", headers={**csrf, "Idempotency-Key": str(uuid4())}
                )
                assert result.status_code == 201, (doc["id"], result.status_code)
                with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
                    canonical = c.execute(
                        text(
                            "SELECT canonical_text FROM evidoc.source_spans "
                            "WHERE workspace_id=:w AND document_id=:d"
                        ),
                        {"w": workspace, "d": original["id"]},
                    ).scalar_one()
                    assert canonical == doc["canonical"]
                indexed = await client.post(
                    prefix + "/index", headers={**csrf, "Idempotency-Key": str(uuid4())}
                )
                assert indexed.status_code == 201, (doc["id"], indexed.status_code)
                names[original["id"]] = doc["id"]
                bindings[doc["id"]] = doc
                counts[doc["id"]] = indexed.json()["chunk_count"]
            all_results = []
            queries = json.loads((ROOT / "queries.json").read_text())
            equivalence = (
                compare_rankings(
                    state,
                    {
                        q["id"]: (state.spaces[0 if q["split"] == "development" else 2], q["query"])
                        for q in queries
                    },
                )
                if compare
                else {}
            )
            if equivalence and not all(equivalence.values()):
                raise RuntimeError("Frozen corpus changed rank, score, identity or provenance")
            for split in ("development", "held_out"):
                workspace = state.spaces[0 if split == "development" else 2]
                cases = []
                for question in [q for q in queries if q["split"] == split]:
                    started = perf_counter()
                    response = search(
                        state.runtime, state.actors[0], workspace, question["query"], 10
                    )
                    elapsed = (perf_counter() - started) * 1000
                    hits = cast(list[dict[str, Any]], response["items"])
                    groups = []
                    ranked = []
                    for hit in hits:
                        document = names[hit["document_id"]]
                        assert bindings[document]["split"] == split
                        assert (
                            hit["text"]
                            == bindings[document]["canonical"][hit["start"] : hit["end"]]
                        )
                        matches = {
                            gold["group"]
                            for gold in question["evidence"]
                            if gold["document"] == document
                            and hit["start"] <= gold["start"]
                            and hit["end"] >= gold["end"]
                        }
                        groups.append(matches)
                        ranked.append(
                            {
                                "document": document,
                                "ordinal": hit["ordinal"],
                                "start": hit["start"],
                                "end": hit["end"],
                                "score": hit["score"],
                                "gold_groups": sorted(matches),
                            }
                        )
                    metrics = measure({g["group"] for g in question["evidence"]}, groups)
                    cases.append(
                        dict(
                            id=question["id"],
                            language=question["language"],
                            category=question["category"],
                            metrics=metrics,
                            results=ranked,
                            latency_ms=round(elapsed, 4),
                        )
                    )
                answerable = [case for case in cases if case["metrics"] is not None]
                no_answer = [case for case in cases if case["metrics"] is None]
                latency = sorted(case["latency_ms"] for case in cases)
                averaged = {
                    key: statistics.mean(c["metrics"][key] for c in answerable)
                    for key in answerable[0]["metrics"]
                }
                strata = {}
                for language in ("en", "fr"):
                    chosen = [c for c in answerable if c["language"] == language]
                    strata[language] = {
                        key: statistics.mean(c["metrics"][key] for c in chosen) for key in averaged
                    }
                all_results.append(
                    dict(
                        split=split,
                        answerable=len(answerable),
                        unanswerable=len(no_answer),
                        family_count=4,
                        metrics=averaged,
                        language_metrics=strata,
                        no_answer_empty=sum(not c["results"] for c in no_answer),
                        latency_ms={
                            "p50": statistics.median(latency),
                            "p95": latency[18],
                            "min": latency[0],
                            "max": latency[-1],
                        },
                        cases=cases,
                    )
                )
            sizes = {}
            with state.admin.connect() as c:
                for table in ("chunks", "index_runs"):
                    sizes[table] = dict(
                        zip(
                            ["table_bytes", "index_bytes", "total_bytes"],
                            c.execute(
                                text(
                                    "SELECT pg_table_size(:t),pg_indexes_size(:t),"
                                    "pg_total_relation_size(:t)"
                                ),
                                {"t": "evidoc." + table},
                            ).one(),
                            strict=True,
                        )
                    )
            plans = {}
            with tenant_transaction(state.runtime, state.actors[0], state.spaces[0]) as c:
                for mode in ("normal", "discourage_seqscan"):
                    if mode == "discourage_seqscan":
                        c.execute(text("SET LOCAL enable_seqscan=off"))
                    plans[mode] = c.execute(
                        text("EXPLAIN (FORMAT JSON) " + SEARCH_SQL),
                        {"query": "fictional", "w": state.spaces[0], "limit": 5, "config": CONFIG},
                    ).scalar_one()
            output = dict(
                dataset=freeze,
                selected_profile=selected,
                profile_sha256=CONFIG,
                splits=all_results,
                index_counts=counts,
                relation_sizes=sizes,
                query_plans=plans,
                notes=[
                    "Fictional engineering corpus; human relevance review pending.",
                    "Single local sample per query; no stable confidence interval.",
                    "Held-out families become exposed regression data after this run.",
                ],
            )
            if equivalence:
                output["baseline_equivalence"] = equivalence
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(json.dumps(output, indent=2, default=str) + "\n")
            for result in all_results:
                print(
                    result["split"],
                    result["metrics"],
                    "empty no-answer",
                    result["no_answer_empty"],
                    "/",
                    result["unanswerable"],
                )
        finally:
            await client_fixture.aclose()
            doc_fixture.close()
            fixture.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "results" / "selected-evaluation.json"
    )
    parser.add_argument(
        "--compare-baseline",
        action="store_true",
        help="Compare the original and current policy against the same recorded fixture data",
    )
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit(
            "Result exists. Use a distinct --output path for a disclosed regression rerun."
        )
    asyncio.run(evaluate(args.output, compare=args.compare_baseline))


if __name__ == "__main__":
    main()
