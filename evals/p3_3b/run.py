"""P3.3b candidate lexical profile: development-only evaluation, query plans and SQL equality.

This module never selects held-out questions (Q41–80). The frozen P3.2-E files stay unchanged
on disk. Their validator, `freeze.validate`, checks backend source hashes, and this candidate
deliberately changes those sources. For this process only, `candidate_validate` replaces it.
It verifies every other frozen file exactly as before. It pins each frozen backend hash to its
bytes at checkpoint 3da7068, and it records candidate hashes separately.
"""

import argparse
import ast
import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
FROZEN = ROOT.parent / "p3_2_e"
CHECKPOINT = "3da7068"
ORIGINAL_PROFILE = "english-plain-ts_rank_cd32"
sys.path[:0] = [str(FROZEN), "scripts", "backend/tests"]

import freeze  # noqa: E402
from evidoc.indexing.profile import CONFIG, LEXICAL_PROFILE, LEXICAL_VERSION  # noqa: E402
from evidoc.indexing.search import SEARCH_SQL  # noqa: E402
from evidoc.workspaces.context import tenant_transaction  # noqa: E402
from sqlalchemy import text  # noqa: E402

Row = dict[str, Any]


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def at_checkpoint(relative: str) -> bytes:
    return subprocess.run(
        ["git", "show", f"{CHECKPOINT}:{relative}"], capture_output=True, check=True
    ).stdout


def source_path(name: str) -> str:
    return "backend/src/evidoc/" + name.split("backend/src/evidoc/", 1)[1]


def candidate_hashes() -> Row:
    frozen = freeze.read("freeze.json")["files"]
    current = freeze.hashes()
    return {
        name: dict(
            frozen=frozen[name],
            checkpoint=digest(at_checkpoint(source_path(name))),
            candidate=current[name],
            changed=current[name] != frozen[name],
        )
        for name in frozen
        if name.startswith("../../backend/")
    }


def candidate_validate() -> None:
    assert __debug__
    frozen = freeze.read("freeze.json")
    current = freeze.hashes()
    assert set(current) == set(frozen["files"])
    for name, value in frozen["files"].items():
        if name.startswith("../../backend/"):
            assert digest(at_checkpoint(source_path(name))) == value, name
        else:
            assert current[name] == value, name
    expected = json.loads(json.dumps(freeze.CONFIGURATION))
    stored = freeze.read("configuration.json")
    assert stored.pop("lexical") == ORIGINAL_PROFILE
    assert expected.pop("lexical") == LEXICAL_PROFILE != ORIGINAL_PROFILE
    assert expected == stored  # model, artifacts, chunk policy, index_sha, fusion, seed, threads
    assert frozen["audit"] == freeze.audit()


def original_sql() -> str:
    tree = ast.parse(at_checkpoint("backend/src/evidoc/indexing/search.py"))
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "SEARCH_SQL":
            value = ast.literal_eval(node.value)
            assert isinstance(value, str)
            return value
    raise AssertionError("checkpoint SEARCH_SQL missing")


def development(output: Path) -> None:
    candidate_validate()
    freeze.validate = candidate_validate  # in-process only; freeze.py is unchanged on disk
    import bench

    asyncio.run(bench.run(output, False))
    record = dict(
        checkpoint=CHECKPOINT,
        lexical_profile=LEXICAL_PROFILE,
        lexical_version=LEXICAL_VERSION,
        original_profile=ORIGINAL_PROFILE,
        index_config_sha=CONFIG,
        hashes=candidate_hashes(),
    )
    bench.save(output / "candidate.json", record)


def report(output: Path) -> None:
    candidate_validate()
    freeze.validate = candidate_validate
    import report as frozen_report

    frozen_report.generate(output)


def summary(plan: Any) -> Row:
    root = plan[0]
    nodes: list[str] = []
    scans: list[Row] = []

    def walk(node: Row) -> None:
        kind = node["Node Type"]
        nodes.append(kind)
        if node.get("Relation Name") == "chunks" or node.get("Index Name") == "ix_chunks_terms":
            scans.append(
                {
                    k: node.get(k)
                    for k in (
                        "Node Type",
                        "Index Name",
                        "Actual Rows",
                        "Actual Loops",
                        "Rows Removed by Filter",
                        "Rows Removed by Index Recheck",
                    )
                    if k in node
                }
            )
        for child in node.get("Plans", []):
            walk(child)

    walk(root["Plan"])
    return dict(
        planning_ms=root["Planning Time"],
        execution_ms=root["Execution Time"],
        nodes=nodes,
        chunk_scans=scans,
        sequential_chunk_scan=any(s["Node Type"] == "Seq Scan" for s in scans),
        gin=any(s.get("Index Name") == "ix_chunks_terms" for s in scans),
    )


def compare_sql(state: Any, workspace: Any, queries: list[tuple[str, str]], repeats: int) -> Row:
    old = original_sql()
    results: Row = {}
    for ident, query in queries:
        params = {"query": query, "w": workspace, "config": CONFIG}
        entry: Row = {"query_chars": len(query)}
        with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
            c.execute(text("SET LOCAL statement_timeout='1000ms'"))
            for limit in (5, 10):
                a = c.execute(text(old), {**params, "limit": limit}).mappings().all()
                b = c.execute(text(SEARCH_SQL), {**params, "limit": limit}).mappings().all()
                ka = [(r["id"], r["score"], r["document_id"], r["ordinal"]) for r in a]
                kb = [(r["id"], r["score"], r["document_id"], r["ordinal"]) for r in b]
                entry[f"limit{limit}"] = dict(
                    original=len(a),
                    candidate=len(b),
                    strict_prefix_equal=kb[: len(ka)] == ka,
                    strict_flags=all(r["strict"] for r in b[: len(a)])
                    and (len(a) == limit or not any(r["strict"] for r in b[len(a) :])),
                    partial_after_strict=len(b) - len(a),
                )
            counts = (
                c.execute(
                    text(
                        "WITH q AS (SELECT plainto_tsquery('pg_catalog.english',:query) AS strict,"
                        " tsvector_to_array(to_tsvector('pg_catalog.english',:query)) AS lexemes)"
                        " SELECT cardinality(q.lexemes) AS lexemes,"
                        " (SELECT count(*) FROM evidoc.chunks ch WHERE ch.workspace_id=:w"
                        "  AND ch.status='published' AND ch.terms @@ q.strict) AS strict_rows,"
                        " (SELECT count(*) FROM evidoc.chunks ch WHERE ch.workspace_id=:w"
                        "  AND ch.status='published' AND EXISTS (SELECT 1 FROM unnest(q.lexemes) l"
                        "  WHERE ch.terms @@ CAST(chr(39) || replace(replace(l,'\\','\\\\'),"
                        "  chr(39),chr(39) || chr(39)) || chr(39) AS tsquery))) AS candidate_rows,"
                        " (SELECT count(*) FROM evidoc.chunks ch WHERE ch.workspace_id=:w"
                        "  AND ch.status='published') AS chunks FROM q"
                    ),
                    params,
                )
                .mappings()
                .one()
            )
            entry["counts"] = dict(counts)
            plans = {}
            for name, sql in (("original", old), ("candidate", SEARCH_SQL)):
                explained = c.execute(
                    text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql), {**params, "limit": 10}
                ).scalar_one()
                plans[name] = summary(explained)
            entry["plans"] = plans
        timings: Row = {}
        for name, sql in (("original", old), ("candidate", SEARCH_SQL)):
            samples = []
            for _ in range(repeats):
                with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
                    c.execute(text("SET LOCAL statement_timeout='1000ms'"))
                    start = perf_counter()
                    c.execute(text(sql), {**params, "limit": 10}).mappings().all()
                    samples.append((perf_counter() - start) * 1000)
            samples.sort()
            timings[name] = dict(
                p50_ms=median(samples),
                p95_ms=samples[max(0, int(0.95 * len(samples)) - 1)],
                max_ms=samples[-1],
                n=len(samples),
            )
        entry["sql_latency"] = timings
        results[ident] = entry
    return results


async def plans(output: Path, repeats: int) -> None:
    assert __debug__
    candidate_validate()
    db = freeze.read("../../.cache/p1.2a/test-database.json")["database"]
    assert re.fullmatch("evidoc_test_[a-f0-9]{12}", db)
    from documents.conftest import api, documents
    from documents.support import headers
    from evaluate_lexical import MIME
    from tenant.conftest import tenant

    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    parts = freeze.read("partitions.json")
    qs = [q for q in freeze.read("questions.json") if parts[q["id"]] == "development"]
    assert [q["id"] for q in qs] == [f"Q{i:02}" for i in range(1, 41)]
    inventory = [d for d in freeze.read("inventory.json") if d["split"] == "development"]
    assert len(inventory) == 15
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-p33b-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        browser = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(browser)
        logging.getLogger("evidoc").setLevel(logging.WARNING)
        try:
            csrf = await headers(client)

            async def ingest(space: Any, body: bytes, mime: str, name: str) -> None:
                base = f"/api/v1/workspaces/{space}"
                reply = await client.post(
                    base + "/documents",
                    content=body,
                    headers={
                        **csrf,
                        "Idempotency-Key": str(uuid4()),
                        "Content-Type": mime,
                        "Upload-Filename": name,
                    },
                )
                assert reply.status_code == 201, reply.status_code
                doc = reply.json()
                url = f"{base}/documents/{doc['id']}/versions/{doc['version_id']}"
                for action in ("extraction", "index"):
                    response = await client.post(
                        url + "/" + action, headers={**csrf, "Idempotency-Key": str(uuid4())}
                    )
                    assert response.status_code == 201, (name, action, response.status_code)

            development_space, large_space = state.spaces[2], state.spaces[0]
            for d in inventory:
                path = FROZEN / d["path"]
                await ingest(development_space, path.read_bytes(), MIME[d["format"]], path.name)
            # The existing broad-query regression source (test_security near-limit case).
            source = ("Record: airfield service instructions. " * 26000)[:962500]
            await ingest(large_space, source.encode(), "text/plain", "near-limit.txt")
            await ingest(state.spaces[2], b"record " * 140, "text/plain", "foreign.txt")
            development_queries = [(q["id"], q["query"]) for q in qs]
            longest = " ".join(
                ["record", "airfield", "service", "instructions"] + [f"zq{n}" for n in range(28)]
            )
            assert len(longest) <= 256
            large_queries = [
                ("broad-single", "record"),
                ("broad-strict", "record airfield service instructions"),
                ("broad-partial", "record zebra"),
                ("broad-longest", longest),
                ("absent", "absentgalacticterm"),
            ]
            result = dict(
                checkpoint=CHECKPOINT,
                candidate_profile=LEXICAL_PROFILE,
                repeats=repeats,
                development=compare_sql(state, development_space, development_queries, repeats),
                large=compare_sql(state, large_space, large_queries, repeats),
            )
            with output.open("x") as handle:
                json.dump(result, handle, ensure_ascii=False, indent=2, default=str)
                handle.write("\n")
        finally:
            await browser.aclose()
            docs.close()
            fixture.close()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["validate", "development", "report", "plans"])
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if args.action == "validate":
        candidate_validate()
        print(json.dumps(candidate_hashes(), indent=2))
    elif args.action == "development":
        development(args.output)
    elif args.action == "report":
        report(args.output)
    else:
        asyncio.run(plans(args.output.resolve(), args.repeats))
