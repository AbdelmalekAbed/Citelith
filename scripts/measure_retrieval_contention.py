"""Compare 4- and 8-chunk scheduling on the native worker and recorded PostgreSQL fixture."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.indexing.retrieval import Mode, retrieve
from httpx2 import AsyncClient
from measure_embedding_worker import fictional_document

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import indexed, worker_command, worker_env  # noqa: E402
from tenant.conftest import TenantFixture, tenant  # noqa: E402

IDLE_MODES: tuple[Mode, ...] = ("semantic", "hybrid")


async def status(client: AsyncClient, url: str, expected: str) -> dict[str, Any]:
    deadline = monotonic() + 120
    while monotonic() < deadline:
        response = await client.get(url)
        assert response.status_code == 200
        row: dict[str, Any] = response.json()
        if row["status"] == expected:
            return row
        assert row["status"] in ("queued", "running")
        await asyncio.sleep(0.05)
    raise RuntimeError("Worker status deadline")


def query(state: TenantFixture, space: int, mode: Mode, check: float) -> dict[str, object]:
    began = monotonic()
    costs: dict[str, float] = {}
    result = retrieve(
        state.runtime,
        state.actors[0],
        state.settings.db_name,
        state.spaces[space],
        "Where are visitor badges issued?",
        1,
        mode,
        began + 7.5,
        lambda: None,
        timings=costs,
    )
    assert result["state"] == "searched" and result["items"]
    return {"mode": mode, "total_ms": (monotonic() - began) * 1000, "scheduled_at": check, **costs}


async def run(destination: Path) -> None:
    destination.mkdir(parents=True)
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-query-contention-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        app = api.__wrapped__(state)  # type: ignore[attr-defined]
        client: AsyncClient = await anext(app)
        results: list[dict[str, object]] = []
        try:
            for size, space in ((4, 0), (8, 2)):
                _, indexed_seed = await indexed(
                    client,
                    state,
                    b"Visitors obtain temporary badges at the east reception desk.",
                    space=space,
                )
                _, target = await indexed(
                    client, state, fictional_document(145000, True), space=space
                )
                log = destination / f"batch-{size}.jsonl"
                with log.open("w") as output:
                    worker = subprocess.Popen(
                        worker_command() + ["--benchmark-batch-chunks", str(size)],
                        env=worker_env(state),
                        stdout=output,
                    )
                    try:
                        assert (
                            await client.post(indexed_seed, headers=await headers(client))
                        ).status_code == 202
                        await status(client, indexed_seed, "succeeded")
                        idle = [
                            await asyncio.to_thread(query, state, space, mode, 0.0)
                            for mode in IDLE_MODES
                            for _ in range(5)
                        ]
                        assert (
                            await client.post(target, headers=await headers(client))
                        ).status_code == 202
                        await status(client, target, "running")
                        started = monotonic()
                        active = []
                        for index in range(12):
                            assert (await client.get(target)).json()["status"] == "running"
                            mode: Mode = "hybrid" if index % 2 else "semantic"
                            active.append(
                                await asyncio.to_thread(
                                    query, state, space, mode, monotonic() - started
                                )
                            )
                            assert (await client.get(target)).json()["status"] == "running"
                        terminal = await status(client, target, "succeeded")
                        assert terminal["attempt"] == 1
                        assert terminal["completed_chunks"] == terminal["total_chunks"]
                        results.append(
                            {
                                "batch_chunks": size,
                                "idle": idle,
                                "active": active,
                                "chunks_completed": terminal["completed_chunks"],
                                "worker": [
                                    json.loads(line) for line in log.read_text().splitlines()
                                ][-1],
                            }
                        )
                        destination.joinpath("results.json").write_text(
                            json.dumps(results, indent=2) + "\n"
                        )
                    finally:
                        worker.terminate()
                        worker.wait(timeout=15)
        finally:
            await app.aclose()
            docs.close()
            fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(run(parser.parse_args().output))
