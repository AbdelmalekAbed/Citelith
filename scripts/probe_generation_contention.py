"""Measure offline generation alongside real E5 work in the recorded disposable fixture."""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.generation.contract import validate
from evidoc.generation.native import GenerationError, NativeGenerator, NativeReply
from measure_embedding_worker import fictional_document
from measure_retrieval_contention import status

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import indexed, worker_command, worker_env  # noqa: E402
from tenant.conftest import tenant  # noqa: E402


def resources(pid: int) -> dict[str, float]:
    process = Path(f"/proc/{pid}")
    status_lines = (process / "status").read_text().splitlines()
    rss = next(line.split()[1] for line in status_lines if line.startswith("VmRSS:"))
    ticks = (process / "stat").read_text().rsplit(")", maxsplit=1)[1].split()[11:13]
    return {"rss_kib": int(rss), "cpu_seconds": sum(map(int, ticks)) / os.sysconf("SC_CLK_TCK")}


def cancel_probe(generator: NativeGenerator, code: str) -> dict[str, object]:
    started = monotonic()
    cutoff = started + 0.25

    def cancel() -> None:
        if monotonic() >= cutoff:
            raise GenerationError(code)

    check: Callable[[], None] = cancel if code == "cancelled" else lambda: None
    old = generator.child
    try:
        generator.request(
            "When is the fictional Iris cart checked?",
            ["The Iris cart is checked on Tuesday."],
            started + 10 if code == "cancelled" else cutoff,
            check,
        )
    except GenerationError as error:
        assert str(error) == code
        assert old and old.poll() is not None and generator.child is None
        return {"result": code, "overrun_ms": (monotonic() - cutoff) * 1000, "reaped": True}
    raise RuntimeError("Expected the local model request to be interrupted")


async def measure(generator: NativeGenerator) -> dict[str, Any]:
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-p3-1-contention-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        app = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(app)
        try:
            _, seed = await indexed(
                client, state, b"Visitors obtain temporary badges at the east reception desk."
            )
            # Write the indexing load in a different workspace from the measured search.
            _, load = await indexed(client, state, fictional_document(200000, True), space=2)
            with (Path(directory) / "worker.jsonl").open("w") as output:
                worker = subprocess.Popen(
                    worker_command(),
                    env=worker_env(state),
                    stdout=output,
                    stderr=subprocess.DEVNULL,
                )
                try:
                    assert (
                        await client.post(seed, headers=await headers(client))
                    ).status_code == 202
                    await status(client, seed, "succeeded")
                    child_ids = (
                        Path(f"/proc/{worker.pid}/task/{worker.pid}/children").read_text().split()
                    )
                    (e5,) = map(int, child_ids)
                    await asyncio.to_thread(generator.start, monotonic() + 25, lambda: None)
                    assert generator.child is not None
                    native = generator.child.pid
                    pids = {
                        "app_and_probe": os.getpid(),
                        "worker": worker.pid,
                        "e5": e5,
                        "llm": native,
                    }
                    results: dict[str, Any] = {}
                    for phase in ("idle", "active"):
                        if phase == "active":
                            assert (
                                await client.post(load, headers=await headers(client))
                            ).status_code == 202
                            await status(client, load, "running")
                        before = {name: resources(pid) for name, pid in pids.items()}
                        started = monotonic()
                        question = "Where do visitors obtain temporary badges?"
                        reply = await client.post(
                            f"/api/v1/workspaces/{state.spaces[0]}/search",
                            json={"query": question, "mode": "semantic", "limit": 5},
                            headers={**await headers(client), "Content-Type": "application/json"},
                        )
                        retrieval_ms = (monotonic() - started) * 1000
                        assert (
                            reply.status_code == 200 and reply.json()["executed_mode"] == "semantic"
                        )
                        evidence = [item["text"] for item in reply.json()["items"]]
                        assert len(evidence) == 1
                        generation = await asyncio.to_thread(
                            generator.request, question, evidence, monotonic() + 45, lambda: None
                        )
                        assert isinstance(generation, NativeReply)
                        answer = validate(generation.raw, evidence)
                        elapsed = (monotonic() - started) * 1000
                        after = {name: resources(pid) for name, pid in pids.items()}
                        still_running = (await client.get(load)).json()["status"] == "running"
                        if phase == "active":
                            assert still_running
                        results[phase] = {
                            "retrieval_ms": retrieval_ms,
                            "observed_search_and_offline_generation_ms": elapsed,
                            "embedding_job_running_at_completion": still_running,
                            "processes_before": before,
                            "processes_after": after,
                            "combined_sample_rss_kib_after": sum(
                                x["rss_kib"] for x in after.values()
                            ),
                            "model": {k: v for k, v in asdict(generation).items() if k != "raw"},
                            "answer": answer.model_dump(),
                        }
                    terminal = await status(client, load, "succeeded")
                    assert terminal["completed_chunks"] == terminal["total_chunks"]
                    results["embedding_job"] = {
                        "status": "succeeded",
                        "chunks": terminal["total_chunks"],
                    }
                    results["cancellation"] = cancel_probe(generator, "cancelled")
                    generator.start(monotonic() + 25, lambda: None)
                    results["deadline"] = cancel_probe(generator, "model_deadline")
                    return results
                finally:
                    worker.terminate()
                    worker.wait(timeout=15)
        finally:
            await app.aclose()
            docs.close()
            fixture.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("executable", "model", "output"):
        parser.add_argument(f"--{option}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh evidence file")
    generator = NativeGenerator(args.executable, args.model)
    try:
        results = asyncio.run(measure(generator))
        with args.output.open("x", encoding="utf-8") as output:
            json.dump(results, output, ensure_ascii=False, indent=2)
            output.write("\n")
    finally:
        generator.close()


if __name__ == "__main__":
    main()
