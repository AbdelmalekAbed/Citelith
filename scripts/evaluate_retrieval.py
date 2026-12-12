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

from check_retrieval_annotations import verify as verify_annotations
from evaluate_lexical import MIME
from evidoc.embeddings.profile import ARTIFACTS, PROFILE, REVISION
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.metrics import measure
from evidoc.indexing.profile import CONFIG, POLICY, TOP_K
from evidoc.indexing.retrieval import LEXICAL_PROFILE, Fusion, Mode, coverage, retrieve
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient, RequestError, TimeoutException
from sqlalchemy import text

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import worker_command, worker_env  # noqa: E402
from tenant.conftest import TenantFixture, tenant  # noqa: E402

HELD_OUT_FREEZE = "e5b03b91bb5e24654473c470d966a49636ec08d9449ca3d21af222505c62d57f"
HELD_OUT_FAMILIES = {"ferry", "cave", "ceramics", "cartotheque"}
METHODS: tuple[Mode, ...] = ("lexical", "semantic", "hybrid")
CUTOFFS = (1, 3, 5, 10)


def frozen_held_out(
    root: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    if not __debug__:
        raise SystemExit("Use the frozen evaluator with Python assertions enabled")
    raw = (root / "freeze-v2.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == HELD_OUT_FREEZE, "Unapproved freeze digest"
    verify_annotations()
    manifest = json.loads(raw)
    assert manifest["fresh_held_out_retrieval"] == "not_run"
    questions = [
        row
        for row in json.loads((root / "queries-v2.json").read_bytes())
        if row["split"] == "held_out"
    ]
    corpus = [
        row for row in json.loads((root / "corpus.json").read_bytes()) if row["split"] == "held_out"
    ]
    assert (
        {row["family"] for row in questions}
        == {row["family"] for row in corpus}
        == HELD_OUT_FAMILIES
    )
    assert len(questions) == 24 and len(corpus) == 12
    assert sum(not row["evidence"] for row in questions) == 8
    assert TOP_K == 10
    selection = json.loads((root / manifest["profile_selection"]).read_bytes())["hybrid"]
    assert (selection["rrf_constant"], selection["candidates_per_channel"]) == (60, 10)
    assert Fusion() == Fusion(60, 10) and selection["relevance_threshold"] is None
    print("PASS: approved v2 digest, 24 held-out questions, 12 originals, fused 60/10")
    return manifest, questions, corpus


def held_out_environment(state: TenantFixture) -> dict[str, Any]:
    with state.runtime.connect() as c:
        runtime = dict(
            c.execute(
                text(
                    "SELECT current_user AS role, session_user AS login, rolsuper AS superuser, "
                    "rolbypassrls AS bypass_rls, rolcreatedb AS create_database, "
                    "rolcreaterole AS create_role "
                    "FROM pg_roles WHERE rolname=current_user"
                )
            )
            .mappings()
            .one()
        )
        assert runtime["role"] == runtime["login"] == "evidoc_runtime"
        assert not any(
            runtime[key] for key in ("superuser", "bypass_rls", "create_database", "create_role")
        )
        postgres = c.execute(text("SHOW server_version")).scalar_one()
        vector = c.execute(
            text("SELECT extversion FROM pg_extension WHERE extname='vector'")
        ).scalar_one()
        revision = c.execute(text("SELECT version_num FROM evidoc.alembic_version")).scalar_one()
    with tenant_transaction(state.runtime, state.actors[0], state.spaces[2]) as c:
        eligible = coverage(c, state.spaces[2])
    assert eligible["lexical_documents"] == eligible["semantic_documents"] == 12
    assert eligible["lexical_chunks"] == eligible["semantic_chunks"] > 0
    return {
        "runtime": runtime,
        "postgres": postgres,
        "pgvector": vector,
        "schema": revision,
        "eligible_corpus": eligible,
        "model_profile": PROFILE,
        "model_revision": REVISION,
        "model_artifacts": {
            name: {"bytes": size, "sha256": digest} for name, (size, digest) in ARTIFACTS.items()
        },
        "lexical_policy": POLICY.decode(),
        "lexical_policy_sha256": CONFIG,
        "lexical_profile": LEXICAL_PROFILE,
        "distance": "exact cosine",
        "cutoff": None,
        "hybrid": {"rrf_constant": 60, "candidate_depth_per_channel": 10},
        "limit": 10,
        "worker_threads": 8,
        "latency_boundary": "authenticated in-process ASGI request to complete response",
        "request_order": METHODS,
    }


async def compare_held_out(
    client: AsyncClient,
    url: str,
    csrf: dict[str, str],
    bindings: dict[str, dict[str, Any]],
    questions: list[dict[str, Any]],
    eligible: dict[str, int],
    journal: Path,
) -> list[dict[str, Any]]:
    cases = []
    # Claim the output before sending the first request. Save each outcome before the next one.
    with journal.open("x", encoding="utf-8") as record:
        for question in questions:
            case = dict(question)
            required = {gold["group"] for gold in question["evidence"]}
            case["groups"] = len(required)
            for mode in METHODS:
                expected_profile = LEXICAL_PROFILE if mode == "lexical" else PROFILE
                started = monotonic()
                outcome: dict[str, Any] = {"status": "failed", "http_status": None}
                hits: list[dict[str, Any]] = []
                groups: list[set[str]] = []
                try:
                    reply = await client.post(
                        url,
                        json={"mode": mode, "limit": 10, "query": question["query"]},
                        headers={**csrf, "Content-Type": "application/json"},
                    )
                except TimeoutException:
                    outcome["code"] = "query_deadline"
                except RequestError as error:
                    outcome["code"] = type(error).__name__
                else:
                    outcome["http_status"] = reply.status_code
                    try:
                        body = reply.json()
                    except ValueError:
                        body = {}
                    if not isinstance(body, dict):
                        body = {}
                    if reply.status_code != 200:
                        outcome["code"] = body.get("code", "http_error")
                    elif body.get("state") != "searched":
                        outcome["code"] = body.get("state", "invalid_response")
                    elif not (
                        body.get("requested_mode") == body.get("executed_mode") == mode
                        and body.get("profile") == expected_profile
                        and body.get("limit") == 10
                        and isinstance(body.get("items"), list)
                        and len(body["items"]) <= 10
                    ):
                        outcome["code"] = "invalid_response"
                    elif body.get("coverage") != eligible:
                        outcome.update(code="coverage_mismatch", coverage=body.get("coverage"))
                    else:
                        outcome.update(status="searched", coverage=body["coverage"])
                outcome["latency_ms"] = (monotonic() - started) * 1000
                if outcome["status"] == "searched":
                    for rank, hit in enumerate(body["items"], 1):
                        doc = bindings[hit["document_id"]]
                        assert doc["split"] == "held_out"
                        assert hit["text"] == doc["canonical"][hit["start"] : hit["end"]]
                        assert not {"vector", "embedding"} & hit.keys()
                        matched = {
                            gold["group"]
                            for gold in question["evidence"]
                            if gold["document"] == doc["id"]
                            and hit["start"] <= gold["start"] < gold["end"] <= hit["end"]
                        }
                        groups.append(matched)
                        hits.append(
                            {**hit, "rank": rank, "document": doc["id"], "groups": sorted(matched)}
                        )
                outcome.update(
                    hits=hits,
                    metrics=measure(required, groups),
                    complete_at=(
                        {str(k): set().union(*groups[:k]) >= required for k in CUTOFFS}
                        if required
                        else None
                    ),
                )
                case[mode] = outcome
                record.write(
                    json.dumps({"id": question["id"], "mode": mode, **outcome}, ensure_ascii=False)
                    + "\n"
                )
                record.flush()
            cases.append(case)
    return cases


def held_out_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    result = aggregate(rows)
    scored = [row for row in rows if row["complete_at"] is not None]
    return {
        **result,
        "successes": len(rows) - result["failures"],
        "successful_empty": sum(row["status"] == "searched" and not row["hits"] for row in rows),
        "complete_counts": {
            str(k): sum(row["complete_at"][str(k)] for row in scored) for k in CUTOFFS
        },
    }


def held_out_pairs(cases: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    result = {}
    for candidate, baseline in (
        ("semantic", "lexical"),
        ("hybrid", "lexical"),
        ("hybrid", "semantic"),
    ):
        rows = []
        for case in cases:
            new, old = case[candidate], case[baseline]
            changes = (
                {key: value - old["metrics"][key] for key, value in new["metrics"].items()}
                if new["metrics"] is not None
                else None
            )
            rows.append(
                {
                    "id": case["id"],
                    "metric_delta": changes,
                    "complete_at_10_delta": (
                        int(new["complete_at"]["10"]) - int(old["complete_at"]["10"])
                        if changes is not None
                        else None
                    ),
                    "unsupported_hit_delta": len(new["hits"]) - len(old["hits"])
                    if changes is None
                    else None,
                    "candidate_status": new["status"],
                    "baseline_status": old["status"],
                }
            )
        result[f"{candidate}_vs_{baseline}"] = rows
    return result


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


async def evaluate(root: Path, destination: Path, dataset: str) -> None:
    held_out = dataset == "held-out-v2"
    historical = dataset == "historical"
    if held_out:
        manifest, questions, corpus = frozen_held_out(root)
    else:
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
                if dataset == "development":
                    for c, depth in ((10, 10), (10, 20), (60, 10)):
                        profiles[f"hybrid_{c}_{depth}"] = ("hybrid", Fusion(c, depth))
                if held_out:
                    environment = held_out_environment(state)
                    profiles["hybrid"] = ("hybrid", Fusion())
                    cases = await compare_held_out(
                        client,
                        f"/api/v1/workspaces/{state.spaces[2]}/search",
                        csrf,
                        bindings,
                        questions,
                        environment["eligible_corpus"],
                        destination.with_suffix(".requests.jsonl"),
                    )
                else:
                    cases = compare(state, bindings, questions, profiles)
                summary = held_out_summary if held_out else aggregate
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
                    "dataset": (
                        "held_out_v2"
                        if held_out
                        else "exposed_regression"
                        if historical
                        else "development_only"
                    ),
                    "manifest": manifest,
                    "configuration": {
                        label: {"mode": mode, "rrf": vars(profile)}
                        for label, (mode, profile) in profiles.items()
                    },
                    "summaries": {
                        split: {
                            method: summary([row[method] for row in rows]) for method in profiles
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
                if held_out:
                    workers = [
                        json.loads(line)
                        for line in destination.with_suffix(".worker.jsonl")
                        .read_text()
                        .splitlines()
                    ]
                    result.update(
                        annotation_file="queries-v2.json",
                        freeze_sha256=HELD_OUT_FREEZE,
                        environment=environment,
                        worker_preparation=workers,
                        pairs=held_out_pairs(cases),
                    )
                with destination.open("x", encoding="utf-8") as output:
                    output.write(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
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
    parser.add_argument("dataset", choices=("historical", "development", "held-out-v2"))
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--verify-only", action="store_true", help="Verify the approved v2 input without retrieval"
    )
    args = parser.parse_args()
    root = Path("evals/p2_3a" if args.dataset == "historical" else "evals/p2_3b_2/comparative")
    if args.verify_only:
        if args.dataset != "held-out-v2":
            parser.error("--verify-only requires held-out-v2")
        frozen_held_out(root)
    else:
        if args.output is None:
            parser.error("--output is required for evaluation")
        if args.output.exists() or args.output.with_suffix(".requests.jsonl").exists():
            parser.error("Choose a fresh output")
        asyncio.run(evaluate(root, args.output, args.dataset))
