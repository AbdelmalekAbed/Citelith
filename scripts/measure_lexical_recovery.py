"""Reproduce broad lexical search in the recorded PostgreSQL worker fixture."""

import argparse
import asyncio
import json
import math
import os
import statistics
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from time import monotonic
from typing import NotRequired, TypedDict
from uuid import UUID, uuid4

from evidoc.indexing.profile import CONFIG
from evidoc.indexing.search import SEARCH_SQL
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from measure_embedding_worker import fictional_document
from sqlalchemy import RowMapping, text

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers, route  # noqa: E402
from embedding.support import worker_command, worker_env  # noqa: E402
from tenant.conftest import TenantFixture, tenant  # noqa: E402

LEGACY_SQL = Path("evals/p2_3b_2/lexical/baseline.sql").read_text()


class Sample(TypedDict):
    status: int
    ms: float
    hits: list[list[object]]
    job_status_after_search: NotRequired[str]


def distribution(samples: list[Sample]) -> dict[str, int | float | None]:
    times = sorted(sample["ms"] for sample in samples)
    return {
        "samples": len(times),
        "timeouts": sum(sample["status"] == 503 for sample in samples),
        "p50_ms": statistics.median(times) if times else None,
        "p95_ms": times[math.ceil(0.95 * len(times)) - 1] if times else None,
        "max_ms": max(times, default=None),
    }


def diagnose(
    state: TenantFixture, directory: Path, label: str, query: str = "record"
) -> dict[str, object]:
    args = {"w": state.spaces[0], "config": CONFIG, "query": query, "limit": 1}
    diagnostic_engine = state.runtime.execution_options(
        isolation_level="REPEATABLE READ", postgresql_readonly=True
    )
    with tenant_transaction(diagnostic_engine, state.actors[0], state.spaces[0]) as connection:
        connection.execute(text("SET LOCAL statement_timeout='60s'"))
        environment = connection.execute(
            text(
                "SELECT current_user, current_setting('server_version'), "
                "current_setting('work_mem'), current_setting('row_security'), "
                "(SELECT extversion FROM pg_extension WHERE extname='vector')"
            )
        ).one()
        assert environment[0] == "evidoc_runtime" and environment[3] == "on"
        plans = {}
        variants = [
            ("ranked_query", SEARCH_SQL),
            ("eligible_chunks", "SELECT id FROM evidoc.chunks WHERE workspace_id=:w"),
        ]
        if SEARCH_SQL.strip() != LEGACY_SQL.strip():
            variants.append(("legacy_sql_current_policy", LEGACY_SQL))
        for key, sql in variants:
            result = connection.execute(
                text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql), args
            ).scalar_one()
            plans[key] = result[0]
        directory.joinpath(f"{label}-plans.json").write_text(
            json.dumps({"environment": list(environment), "plans": plans}, indent=2) + "\n"
        )
        args["limit"] = 10
        started = monotonic()
        rows = connection.execute(text(SEARCH_SQL), args).mappings().all()
        ranked = [
            [str(row["id"]), row["sha256"], row["start_offset"], row["end_offset"], row["score"]]
            for row in rows
        ]
        return {"diagnostic_top_10": ranked, "diagnostic_top_10_ms": (monotonic() - started) * 1000}


def compare_rankings(state: TenantFixture, cases: dict[str, tuple[UUID, str]]) -> dict[str, bool]:
    """Compare both schema revisions against identical IDs and data."""

    def ranked(sql: str) -> dict[str, Sequence[RowMapping]]:
        results = {}
        for label, (workspace, value) in cases.items():
            with tenant_transaction(state.runtime, state.actors[0], workspace) as connection:
                connection.execute(text("SET LOCAL statement_timeout='60s'"))
                # Exact results of the legacy expression do not require compiling its plan.
                connection.execute(text("SET LOCAL jit=off"))
                results[label] = (
                    connection.execute(
                        text(sql),
                        {"w": workspace, "config": CONFIG, "query": value, "limit": 10},
                    )
                    .mappings()
                    .all()
                )
        return results

    def migrate(direction: str, version: str) -> None:
        assert state.settings.db_name.startswith("evidoc_test_")
        subprocess.run(
            [sys.executable, "-m", "alembic", direction, version],
            env=worker_env(state),
            check=True,
            timeout=60,
        )

    after = ranked(SEARCH_SQL)
    migrate("downgrade", "0008_embedding_worker")
    try:
        before = ranked(LEGACY_SQL)
    finally:
        migrate("upgrade", "head")
    return {
        label: [dict(row) for row in before[label]]
        == [
            {key: value for key, value in row.items() if key != "workspace_id"}
            for row in after[label]
        ]
        for label in cases
    }


async def run(directory: Path, repeats: int, equivalence: bool) -> None:
    directory.mkdir(parents=True)
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-lexical-recovery-") as root:
        doc_fixture = documents.__wrapped__(state, Path(root))  # type: ignore[attr-defined]
        state = next(doc_fixture)
        api_fixture = api.__wrapped__(state)  # type: ignore[attr-defined]
        client: AsyncClient = await anext(api_fixture)
        csrf = await headers(client)

        def request_headers(mime: str = "text/plain") -> dict[str, str]:
            return {**csrf, "Content-Type": mime, "Idempotency-Key": str(uuid4())}

        async def probe() -> Sample:
            started = monotonic()
            response = await client.post(
                f"/api/v1/workspaces/{state.spaces[0]}/search",
                json={"query": "record", "limit": 1},
                headers=request_headers("application/json"),
            )
            ms = (monotonic() - started) * 1000
            body = response.json()
            assert response.status_code in {200, 503}, response.status_code
            if response.status_code == 503:
                assert body.get("code") == "query_deadline"
            return {
                "status": response.status_code,
                "ms": ms,
                "hits": [[item["chunk_id"], item["score"]] for item in body.get("items", [])],
            }

        results: list[dict[str, object]] = []
        with directory.joinpath("worker.jsonl").open("w") as log:
            worker = subprocess.Popen(worker_command(), env=worker_env(state), stdout=log)
            try:
                cumulative = 0
                for dense in (False, True):
                    for length in (155, 108500, 962500):
                        raw = fictional_document(length, dense)
                        created = await client.post(
                            route(state), content=raw, headers=request_headers()
                        )
                        assert created.status_code == 201, created.status_code
                        doc = created.json()
                        prefix = f"{route(state)}/{doc['id']}/versions/{doc['version_id']}"
                        for step in ("extraction", "index"):
                            published = await client.post(
                                prefix + "/" + step, headers=request_headers()
                            )
                            assert published.status_code == 201, (step, published.status_code)
                        cumulative += published.json()["chunk_count"]
                        final = dense and length == 962500
                        idle = [await probe() for _ in range(repeats if final else 2)]
                        diagnostic = diagnose(state, directory, "6-idle") if final else {}
                        job_url = prefix + "/embeddings"
                        queued = await client.post(job_url, headers=request_headers())
                        assert queued.status_code == 202, queued.status_code
                        active: list[Sample] = []
                        began = monotonic()
                        while True:
                            status = (await client.get(job_url)).json()["status"]
                            if status == "succeeded":
                                break
                            assert status in {"queued", "running"} and worker.poll() is None
                            assert monotonic() - began < 320
                            if status == "running" and len(active) < (repeats if final else 2):
                                sample = await probe()
                                sample["job_status_after_search"] = (
                                    await client.get(job_url)
                                ).json()["status"]
                                active.append(sample)
                            await asyncio.sleep(
                                0.05 if len(active) < (repeats if final else 2) else 0.5
                            )
                        if final:
                            assert len(active) == repeats and all(
                                sample["job_status_after_search"] == "running" for sample in active
                            )
                            if equivalence:
                                queries = (
                                    "record",
                                    "record 00012",
                                    "temporary badges",
                                    "the and",
                                    "gullarch",
                                )
                                match = compare_rankings(
                                    state, {value: (state.spaces[0], value) for value in queries}
                                )
                                directory.joinpath("equivalence.json").write_text(
                                    json.dumps(match, indent=2) + "\n"
                                )
                                assert all(match.values())
                        result = {
                            "workload": "identifiers" if dense else "bilingual",
                            "canonical_codepoints": length,
                            "bytes": len(raw),
                            "accumulated_documents": len(results) + 1,
                            "accumulated_chunks": cumulative,
                            "idle": distribution(idle),
                            "active": distribution(active),
                            "idle_samples": idle,
                            "active_samples": active,
                            **diagnostic,
                        }
                        results.append(result)
                        directory.joinpath("results.json").write_text(
                            json.dumps(results, indent=2) + "\n"
                        )
                        print(
                            json.dumps(
                                {
                                    k: result[k]
                                    for k in (
                                        "workload",
                                        "canonical_codepoints",
                                        "accumulated_chunks",
                                        "idle",
                                        "active",
                                    )
                                }
                            ),
                            flush=True,
                        )
            finally:
                worker.terminate()
                worker.wait(timeout=30)
                await api_fixture.aclose()
                doc_fixture.close()
                fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=20)
    parser.add_argument("--equivalence", action="store_true")
    args = parser.parse_args()
    if args.repeats < 20:
        parser.error("At least 20 full-load requests per condition are required")
    asyncio.run(run(args.output, args.repeats, args.equivalence))
