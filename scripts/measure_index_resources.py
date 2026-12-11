"""Measure three fictional inputs in the recorded disposable PostgreSQL fixture only."""

import asyncio
import json
import os
import resource
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from time import perf_counter
from uuid import UUID, uuid4

from evidoc.documents.recovery import reconcile
from evidoc.indexing.search import search
from evidoc.indexing.service import publish
from evidoc.workspaces.context import tenant_transaction
from sqlalchemy import text

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers, store  # noqa: E402
from tenant.conftest import tenant  # noqa: E402


async def main() -> None:
    for flag in ("TENANT", "DOCUMENT"):
        os.environ["EVIDOC_RUN_" + flag + "_TESTS"] = "1"
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    samples = []
    with tempfile.TemporaryDirectory(prefix="evidoc-index-measure-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        state = next(docs)
        clients = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(clients)
        try:
            for name, canonical in (
                ("small", "Harbor pump inspection policy.\n" * 5),
                ("medium", "Harbor pump inspection policy.\n" * 3500),
                ("near_canonical_limit", ("Pump inspection policy. " + "x" * 850 + "\n") * 1100),
            ):
                base = f"/api/v1/workspaces/{state.spaces[0]}/documents"
                response = await client.post(
                    base, content=canonical.encode(), headers=await headers(client)
                )
                assert response.status_code == 201
                doc = response.json()
                prefix = base + "/" + doc["id"] + "/versions/" + doc["version_id"]
                assert (
                    await client.post(prefix + "/extraction", headers=await headers(client))
                ).status_code == 201
                started = perf_counter()
                with closing(store(state)) as storage:
                    run, _ = publish(
                        state.runtime,
                        storage,
                        state.actors[0],
                        state.spaces[0],
                        UUID(doc["id"]),
                        UUID(doc["version_id"]),
                        uuid4(),
                    )
                elapsed = (perf_counter() - started) * 1000
                with tenant_transaction(state.runtime, state.actors[0], state.spaces[0]) as c:
                    maximum, body_bytes, payload = c.execute(
                        text(
                            "SELECT max(length(body)),sum(octet_length(body)),sum(payload_bytes) "
                            "FROM evidoc.chunks WHERE index_id=:r"
                        ),
                        {"r": run["id"]},
                    ).one()
                samples.append(
                    dict(
                        case=name,
                        canonical_codepoints=len(canonical),
                        input_bytes=len(canonical.encode()),
                        chunks=run["chunk_count"],
                        max_chunk_codepoints=maximum,
                        repeated_body_bytes=body_bytes,
                        logical_payload_bytes=payload,
                        indexing_ms=round(elapsed, 3),
                    )
                )
            with state.admin.connect() as c:
                sizes = {
                    table: dict(
                        zip(
                            ("table_bytes", "index_bytes", "total_bytes"),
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
                    for table in ("chunks", "index_runs")
                }
            # Demonstrate the documented committed-health boundary on the final fixture.
            with state.admin.connect() as c:
                key = c.execute(
                    text("SELECT storage_key FROM evidoc.document_versions WHERE id=:v"),
                    {"v": doc["version_id"]},
                ).scalar_one()
            with closing(store(state)) as storage:
                storage.remove("objects", key)
                with tenant_transaction(state.runtime, state.actors[0], state.spaces[0]) as c:
                    assert (
                        c.execute(
                            text("SELECT count(*) FROM evidoc.chunks WHERE document_id=:d"),
                            {"d": doc["id"]},
                        ).scalar_one()
                        == run["chunk_count"]
                    )
                assert reconcile(state.admin, storage).missing == 1
            with tenant_transaction(state.runtime, state.actors[0], state.spaces[0]) as c:
                assert (
                    c.execute(
                        text("SELECT count(*) FROM evidoc.chunks WHERE document_id=:d"),
                        {"d": doc["id"]},
                    ).scalar_one()
                    == 0
                )
            assert (await client.get(prefix + "/index")).status_code == 404
            hits = search(state.runtime, state.actors[0], state.spaces[0], "Harbor", 10)["items"]
            assert isinstance(hits, list) and hits
            assert all(hit["document_id"] != doc["id"] for hit in hits)
            Path(".cache/p2.3a/resources.json").write_text(
                json.dumps(
                    dict(
                        samples=samples,
                        cumulative_relation_sizes=sizes,
                        process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                        missing_original={
                            "raw_chunks_visible_before_committed_health_check": True,
                            "raw_chunks_denied_after_health_commit": True,
                            "index_status_http": 404,
                            "search_excludes_missing_and_preserves_other_sources": True,
                        },
                        notes=[
                            "One local sample per fictional case; no throughput guarantee.",
                            "Timing: claim/compute/SQL; excludes upload/extraction.",
                            "Peak RSS: cumulative application/fixture memory.",
                            "TOAST/index sizes include three cases; logical cap excludes WAL/disk.",
                            "Reused fixture allocation can include prior test churn/dead tuples.",
                        ],
                    ),
                    indent=2,
                )
                + "\n"
            )
            print("PASS: three real PostgreSQL resource samples; no main data changed")
        finally:
            await clients.aclose()
            docs.close()
            fixture.close()


if __name__ == "__main__":
    asyncio.run(main())
