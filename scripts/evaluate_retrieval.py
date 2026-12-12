"""Compare all three methods on fictional data and a native worker using the recorded fixture."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import mean, median
from time import monotonic
from typing import Any, cast
from uuid import uuid4

from evaluate_lexical import MIME
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.metrics import measure
from evidoc.indexing.retrieval import Fusion, Mode, retrieve
from sqlalchemy import text

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import worker_command, worker_env  # noqa: E402
from tenant.conftest import TenantFixture, tenant  # noqa: E402


def aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    scored = [row["metrics"] for row in rows if row["metrics"] is not None]
    times = sorted(row["latency_ms"] for row in rows)
    return {
        "queries": len(rows),
        "answerable": len(scored),
        "failures": sum(row["status"] != "searched" for row in rows),
        "timeouts": sum(
            row.get("code") in ("query_deadline", "query_inference_deadline") for row in rows
        ),
        "unsupported": sum(row["metrics"] is None for row in rows),
        "unsupported_hits": sum(len(row["hits"]) for row in rows if row["metrics"] is None),
        "unsupported_empty": sum(
            row["metrics"] is None and row["status"] == "searched" and not row["hits"]
            for row in rows
        ),
        "metrics": {key: mean(case[key] for case in scored) for key in scored[0]} if scored else {},
        "p50_ms": median(times) if times else None,
        "p95_ms": times[(95 * len(times) + 99) // 100 - 1] if times else None,
    }


def paired(cases: list[dict[str, Any]], modes: list[str]) -> dict[str, list[dict[str, object]]]:
    result: dict[str, list[dict[str, object]]] = {}
    for mode in modes:
        changes = []
        for case in cases:
            baseline, chosen = case["lexical"]["metrics"], case[mode]["metrics"]
            if baseline is None:
                continue
            deltas = {key: value - baseline[key] for key, value in chosen.items()}
            if any(deltas.values()):
                changes.append({"query": case["id"], "deltas": deltas})
        result[mode] = changes
    return result


def compare(
    state: TenantFixture,
    bindings: dict[str, dict[str, Any]],
    questions: list[dict[str, Any]],
    profiles: dict[str, tuple[Mode, Fusion]],
) -> list[dict[str, Any]]:
    cases = []
    for question in questions:
        workspace = state.spaces[0 if question["split"] == "development" else 2]
        required = {gold["group"] for gold in question["evidence"]}
        case: dict[str, Any] = {
            key: question[key] for key in ("id", "language", "category", "split")
        }
        case["groups"] = len(required)
        for label, (mode, profile) in profiles.items():
            times: dict[str, float] = {}
            started = monotonic()
            outcome: dict[str, Any] = {"status": "searched"}
            hits: list[dict[str, Any]] = []
            groups: list[set[str]] = []
            try:
                result = retrieve(
                    state.runtime,
                    state.actors[0],
                    state.settings.db_name,
                    workspace,
                    question["query"],
                    10,
                    mode,
                    started + 7.5,
                    lambda: None,
                    profile=profile,
                    timings=times,
                )
                outcome["status"] = result["state"]
                outcome["coverage"] = result["coverage"]
                for hit in cast(list[dict[str, Any]], result["items"]):
                    document = bindings[hit["document_id"]]
                    assert document["split"] == question["split"]
                    assert hit["text"] == document["canonical"][hit["start"] : hit["end"]]
                    representation = hit.get("representation")
                    # The result displays the whole source chunk around the match.
                    evidence = {
                        gold["group"]
                        for gold in question["evidence"]
                        if gold["document"] == document["id"]
                        and hit["start"] <= gold["start"] < gold["end"] <= hit["end"]
                    }
                    groups.append(evidence)
                    hits.append(
                        {
                            "document": document["id"],
                            "ordinal": hit["ordinal"],
                            "start": hit["start"],
                            "end": hit["end"],
                            "score": hit["score"],
                            "groups": sorted(evidence),
                            "representation": representation,
                        }
                    )
            except IndexFailure as error:
                outcome.update(status="failed", code=error.code, http_status=error.status)
            outcome.update(
                metrics=measure(required, groups),
                hits=hits,
                latency_ms=(monotonic() - started) * 1000,
                costs=times,
            )
            case[label] = outcome
        cases.append(case)
    return cases


async def evaluate(root: Path, destination: Path, historical: bool) -> None:
    manifest = json.loads((root / "freeze.json").read_text())
    for filename, digest in manifest["files"].items():
        assert hashlib.sha256((root / filename).read_bytes()).hexdigest() == digest
    corpus = json.loads((root / "corpus.json").read_text())
    questions = json.loads((root / "queries.json").read_text())
    if not historical:
        corpus = [doc for doc in corpus if doc["split"] == "development"]
        questions = [question for question in questions if question["split"] == "development"]
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-retrieval-eval-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        browser = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(browser)
        logging.getLogger("evidoc").setLevel(logging.WARNING)
        csrf = await headers(client)

        def request_headers(
            mime: str = "text/plain", filename: str | None = None
        ) -> dict[str, str]:
            given = {**csrf, "Content-Type": mime, "Idempotency-Key": str(uuid4())}
            if filename:
                given["Upload-Filename"] = filename
            return given

        bindings = {}
        with destination.with_suffix(".worker.jsonl").open("x") as log:
            worker = subprocess.Popen(worker_command(), env=worker_env(state), stdout=log)
            try:
                for doc in corpus:
                    workspace = state.spaces[0 if doc["split"] == "development" else 2]
                    base = f"/api/v1/workspaces/{workspace}/documents"
                    raw = (root / doc["path"]).read_bytes()
                    assert hashlib.sha256(raw).hexdigest() == doc["sha256"]
                    created = await client.post(
                        base,
                        content=raw,
                        headers=request_headers(
                            MIME[doc["format"]], f"{doc['id']}.{doc['format']}"
                        ),
                    )
                    assert created.status_code == 201, (doc["id"], created.status_code)
                    row = created.json()
                    bindings[row["id"]] = doc
                    prefix = f"{base}/{row['id']}/versions/{row['version_id']}"
                    for step in ("extraction", "index", "embeddings"):
                        response = await client.post(prefix + "/" + step, headers=request_headers())
                        assert response.status_code == (202 if step == "embeddings" else 201), (
                            step,
                            doc["id"],
                            response.status_code,
                        )
                    with state.admin.connect() as c:
                        canonical = c.execute(
                            text(
                                "SELECT canonical_text FROM evidoc.source_spans "
                                "WHERE document_id=:d"
                            ),
                            {"d": row["id"]},
                        ).scalar_one()
                    assert canonical == doc["canonical"], doc["id"]
                    started = monotonic()
                    while True:
                        job = (await client.get(prefix + "/embeddings")).json()
                        if job["status"] == "succeeded":
                            break
                        assert job["status"] in {"queued", "running"} and worker.poll() is None
                        assert monotonic() - started < 320
                        await asyncio.sleep(0.2)
                profiles: dict[str, tuple[Mode, Fusion]] = {
                    "lexical": ("lexical", Fusion()),
                    "semantic": ("semantic", Fusion()),
                    "hybrid": ("hybrid", Fusion(60, 20)),
                }
                if not historical:
                    for c, depth in ((10, 10), (10, 20), (60, 10)):
                        profiles[f"hybrid_{c}_{depth}"] = ("hybrid", Fusion(c, depth))
                cases = compare(state, bindings, questions, profiles)
                strata = {
                    "all": cases,
                    **{
                        split: [c for c in cases if c["split"] == split]
                        for split in sorted({c["split"] for c in cases})
                    },
                    **{lang: [c for c in cases if c["language"] == lang] for lang in ("en", "fr")},
                    **{
                        cat: [c for c in cases if c["category"] == cat]
                        for cat in sorted({c["category"] for c in cases})
                    },
                    "multi_evidence": [c for c in cases if c["groups"] > 1],
                }
                with state.admin.connect() as c:
                    sizes = c.execute(
                        text(
                            "SELECT pg_table_size('evidoc.embedding_vectors'),"
                            "pg_indexes_size('evidoc.embedding_vectors'),"
                            "coalesce(sum(payload_bytes),0) FROM evidoc.embedding_vectors"
                        )
                    ).one()
                result = {
                    "dataset": "exposed_regression" if historical else "development_only",
                    "manifest": manifest,
                    "configuration": {
                        label: {"mode": mode, "rrf": vars(profile)}
                        for label, (mode, profile) in profiles.items()
                    },
                    "summaries": {
                        split: {
                            method: aggregate([row[method] for row in rows]) for method in profiles
                        }
                        for split, rows in strata.items()
                    },
                    "allocated_vector_table_bytes": sizes[0],
                    "allocated_vector_index_bytes": sizes[1],
                    "logical_vector_bytes": sizes[2],
                    "cases": cases,
                    "paired_against_lexical": paired(
                        cases, [m for m in profiles if m != "lexical"]
                    ),
                }
                destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
                print(json.dumps(result["summaries"]["all"]))
                if any(
                    case[method]["status"] != "searched" for case in cases for method in profiles
                ):
                    raise RuntimeError("Retrieval failures recorded")
            finally:
                worker.terminate()
                worker.wait(timeout=30)
                await browser.aclose()
                docs.close()
                fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=("historical", "development"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output")
    historical = args.dataset == "historical"
    asyncio.run(
        evaluate(
            Path("evals/p2_3a" if historical else "evals/p2_3b_2/comparative"),
            args.output,
            historical,
        )
    )
