"""Measure complete P2.3b.1 lifecycles using only the recorded disposable database."""

import argparse
import asyncio
import json
import os
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic
from uuid import uuid4

from sqlalchemy import text

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers, route  # noqa: E402
from embedding.support import worker_command, worker_env  # noqa: E402
from tenant.conftest import tenant  # noqa: E402

EN = "Staff collect temporary badges from the east reception desk."
FR = "Les visiteurs retirent leur badge temporaire à la réception est."


def fictional_document(length: int, dense: bool) -> bytes:
    notes = "A!b?C:d#E;f/G.h!J?k:M#n;P/q.r!S?t:U#v;W/x.y!Z?" * 3 if dense else EN + " " + FR
    entries = (
        f"Record {i:05d}. {notes}" + ("\n" if i % 3 == 2 else " ")
        for i in range(length // len(notes) + 1)
    )
    return "".join(entries)[:length].encode()


async def run(destination: Path, threads: int, calibration: bool, near_only: bool) -> None:
    os.environ.update(EVIDOC_RUN_DOCUMENT_TESTS="1", EVIDOC_RUN_TENANT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    results = []
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="evidoc-embedding-bench-") as directory:
        doc_fixture = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        state = next(doc_fixture)
        api_fixture = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(api_fixture)
        csrf = await headers(client)

        def request_headers(mime: str = "text/plain") -> dict[str, str]:
            return {**csrf, "Content-Type": mime, "Idempotency-Key": str(uuid4())}

        async def prepare(body: bytes) -> str:
            uploaded = await client.post(route(state), content=body, headers=request_headers())
            assert uploaded.status_code == 201, uploaded.status_code
            doc = uploaded.json()
            prefix = f"{route(state)}/{doc['id']}/versions/{doc['version_id']}"
            for step in ("extraction", "index"):
                published = await client.post(prefix + "/" + step, headers=request_headers())
                assert published.status_code == 201, published.status_code
            return prefix + "/embeddings"

        with (Path(directory) / "worker.jsonl").open("w+") as log:
            worker = subprocess.Popen(
                worker_command(threads=threads) + ["--probe-fictional-query"],
                env=worker_env(state),
                stdout=log,
                stderr=subprocess.DEVNULL,
            )
            try:
                for dense in (False, True):
                    sizes = (
                        (27200,)
                        if calibration
                        else (962500,)
                        if near_only
                        else (155, 108500, 962500)
                    )
                    for length in sizes:
                        body = fictional_document(length, dense)
                        url = await prepare(body)

                        async def lexical_probe() -> tuple[int, float, int]:
                            started = monotonic()
                            response = await client.post(
                                f"/api/v1/workspaces/{state.spaces[0]}/search",
                                json={"query": "record", "limit": 1},
                                headers=request_headers("application/json"),
                            )
                            assert response.status_code in {200, 503}, response.status_code
                            if response.status_code == 503:
                                assert response.json().get("code") == "query_deadline"
                            return (
                                response.status_code,
                                monotonic() - started,
                                (
                                    len(response.json()["items"])
                                    if response.status_code == 200
                                    else 0
                                ),
                            )

                        idle = [await lexical_probe() for _ in range(2)]
                        initiate_headers = request_headers()
                        t = monotonic()
                        queued = await client.post(url, headers=initiate_headers)
                        enqueue = monotonic() - t
                        assert queued.status_code == 202, queued.status_code
                        job = queued.json()["id"]
                        search_samples = []
                        unrelated_upload_seconds = None
                        while True:
                            assert worker.poll() is None, "Worker ended prematurely"
                            response = await client.get(url)
                            assert response.status_code == 200
                            status = response.json()["status"]
                            if status == "succeeded":
                                break
                            assert status in {"queued", "running"}, response.json()["error_code"]
                            assert monotonic() - t < 320, "Worker did not complete bounded workload"
                            if status == "running":
                                search_samples.append(await lexical_probe())
                                if near_only and unrelated_upload_seconds is None:
                                    started = monotonic()
                                    uploaded = await client.post(
                                        route(state, 2),
                                        content=f"Unrelated upload during {dense}".encode(),
                                        headers=request_headers(),
                                    )
                                    assert uploaded.status_code == 201
                                    unrelated_upload_seconds = monotonic() - started
                            await asyncio.sleep(1)
                        observed = monotonic() - t
                        with state.admin.connect() as c:
                            queue, total, representations, payload, bytes_table, bytes_index = (
                                c.execute(
                                    text(
                                        "SELECT extract(epoch FROM j.claimed_at-j.queued_at),"
                                        "extract(epoch FROM j.finished_at-j.created_at),"
                                        "j.representation_count,sum(v.payload_bytes),"
                                        "pg_table_size('evidoc.embedding_vectors'),"
                                        "pg_indexes_size('evidoc.embedding_vectors') "
                                        "FROM evidoc.embedding_jobs j "
                                        "JOIN evidoc.embedding_vectors v "
                                        "ON v.job_id=j.id WHERE j.id=:j GROUP BY j.id"
                                    ),
                                    {"j": job},
                                ).one()
                            )
                        search_times = [sample[1] for sample in search_samples]
                        result = {
                            "workload": "identifiers" if dense else "bilingual",
                            "canonical_codepoints": length,
                            "source_bytes": len(body),
                            "enqueue_seconds": enqueue,
                            "unrelated_upload_seconds": unrelated_upload_seconds,
                            "queue_wait_seconds": float(queue),
                            "db_total_seconds": float(total),
                            "observed_seconds": observed,
                            "vectors": representations,
                            "payload_bytes": payload,
                            "cumulative_table_bytes": bytes_table,
                            "cumulative_index_bytes": bytes_index,
                            "lexical_samples": len(search_times),
                            "lexical_idle": idle,
                            "lexical_inference": search_samples,
                            "lexical_deadlines": sum(row[0] == 503 for row in search_samples),
                            "lexical_median_seconds": statistics.median(search_times)
                            if search_times
                            else None,
                            "lexical_max_seconds": max(search_times, default=None),
                        }
                        results.append(result)
                        print(json.dumps(result), flush=True)
                cancellation = None
                if not calibration:
                    url = await prepare(fictional_document(108510, True))
                    queued = await client.post(url, headers=request_headers())
                    assert queued.status_code == 202
                    while (await client.get(url)).json()["status"] == "queued":
                        await asyncio.sleep(0.05)
                    cancellation_headers = request_headers()
                    start = monotonic()
                    cancelled = await client.post(url + "/cancel", headers=cancellation_headers)
                    assert (
                        cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
                    )
                    accepted = monotonic() - start
                    for _ in range(200):
                        log.seek(0)
                        if any(json.loads(line).get("state") == "attempt_ended" for line in log):
                            break
                        await asyncio.sleep(0.05)
                    else:
                        raise AssertionError("Cancellation was not observed by the worker")
                    cancellation = {
                        "terminal_api_seconds": accepted,
                        "worker_observed_seconds": monotonic() - start,
                    }
                log.seek(0)
                processed = [json.loads(line) for line in log if line.startswith("{")]
                successful = [item for item in processed if item.get("state") == "succeeded"]
                assert len(successful) == len(results)
                for result, metrics in zip(results, successful, strict=True):
                    assert result["vectors"] == metrics["representations"]
                    result.update(metrics)
                destination.write_text(
                    json.dumps(
                        {"threads": threads, "runs": results, "cancellation": cancellation},
                        indent=2,
                    )
                    + "\n"
                )
            finally:
                worker.terminate()
                worker.wait(timeout=30)
                await api_fixture.aclose()
                doc_fixture.close()
                fixture.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threads", type=int, choices=(4, 8, 12), default=8)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--calibration", action="store_true")
    selection.add_argument("--near-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Choose a new benchmark output")
    asyncio.run(run(args.output, args.threads, args.calibration, args.near_only))


if __name__ == "__main__":
    main()
