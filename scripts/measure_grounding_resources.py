"""Measure P3.1-R with fictional data on the existing recorded disposable database."""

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

from evaluate_grounding_recovery import measure
from evidoc.generation.native import QWEN3, GenerationError, NativeGenerator
from evidoc.generation.nli import Verifier
from measure_embedding_worker import fictional_document
from measure_retrieval_contention import status
from probe_generation_contention import cancel_probe, resources

sys.path.insert(0, str(Path("backend/tests").resolve()))
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import indexed, worker_command, worker_env  # noqa: E402
from tenant.conftest import tenant  # noqa: E402


def memory() -> dict[str, int]:
    lines = Path("/proc/meminfo").read_text().splitlines()
    fields = ("MemAvailable:", "SwapFree:")
    result = {
        line.split()[0][:-1] + "_kib": int(line.split()[1])
        for line in lines
        if line.startswith(fields)
    }
    for line in Path("/proc/vmstat").read_text().splitlines():
        name, value = line.split()
        if name in {"pswpin", "pswpout", "oom_kill"}:
            result[name] = int(value)
    return result


def database_rss() -> int:
    result = subprocess.run(["ps", "-C", "postgres", "-o", "rss="], capture_output=True, text=True)
    return sum(map(int, result.stdout.split()))


def interrupt_verifier(verifier: Verifier, reason: str) -> dict[str, float | bool]:
    verifier.start(monotonic() + 20, lambda: None)
    child = verifier.child
    started = monotonic()
    cutoff = started + 0.02

    def check() -> None:
        if reason == "cancel" and monotonic() >= cutoff:
            raise GenerationError("cancelled")

    pair = (
        "The fictional Lark workshop keeps paint on the shelf. " * 30,
        "The fictional Lark workshop keeps paint on the shelf.",
    )
    try:
        verifier.classify([pair] * 12, started + 15 if reason == "cancel" else cutoff, check)
    except GenerationError as error:
        assert str(error) == ("cancelled" if reason == "cancel" else "model_deadline")
        assert verifier.child is None and child and child.poll() is not None
        return {"overrun_ms": (monotonic() - cutoff) * 1000, "reaped": True}
    raise RuntimeError("Expected actual verifier interruption")


async def run(model: NativeGenerator, verifier: Verifier, recipe: int) -> dict[str, Any]:
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-grounding-resources-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        app = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(app)
        try:
            _, source = await indexed(
                client, state, b"Visitors obtain temporary badges at the east reception desk."
            )
            _, workload = await indexed(client, state, fictional_document(440000, True), space=2)
            worker = subprocess.Popen(
                worker_command(),
                env=worker_env(state),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            try:
                queued = await client.post(source, headers=await headers(client))
                assert queued.status_code == 202
                await status(client, source, "succeeded")
                children = Path(f"/proc/{worker.pid}/task/{worker.pid}/children")
                (e5_pid,) = map(int, children.read_text().split())
                model_started = monotonic()
                model.start(model_started + 20, lambda: None)
                model_ms = (monotonic() - model_started) * 1000
                verifier_started = monotonic()
                verifier.start(verifier_started + 20, lambda: None)
                verifier_ms = (monotonic() - verifier_started) * 1000
                assert model.child and verifier.child
                actors = {
                    "api_and_probe": os.getpid(),
                    "worker": worker.pid,
                    "e5": e5_pid,
                    "generator": model.child.pid,
                    "verifier": verifier.child.pid,
                }

                def sample() -> dict[str, Any]:
                    return {
                        "processes": {name: resources(pid) for name, pid in actors.items()},
                        "postgresql_all_visible_rss_kib": database_rss(),
                        "host": memory(),
                    }

                results: dict[str, Any] = {
                    "generator_cold_ms": model_ms,
                    "verifier_cold_ms": verifier_ms,
                }
                for phase in ("idle", "active"):
                    if phase == "active":
                        queued = await client.post(workload, headers=await headers(client))
                        assert queued.status_code == 202
                        await status(client, workload, "running")
                    samples = [sample()]
                    started = monotonic()
                    question = "Where do visitors obtain temporary badges?"
                    found = await client.post(
                        f"/api/v1/workspaces/{state.spaces[0]}/search",
                        json={"query": question, "mode": "semantic", "limit": 5},
                        headers={**await headers(client), "Content-Type": "application/json"},
                    )
                    assert found.status_code == 200 and found.json()["executed_mode"] == "semantic"
                    context = [x["text"] for x in found.json()["items"]]
                    search_ms = (monotonic() - started) * 1000
                    task = asyncio.create_task(
                        asyncio.to_thread(
                            measure,
                            {"question": question, "context": context},
                            model,
                            verifier,
                            0.98,
                            False,
                            recipe,
                        )
                    )
                    while not task.done():
                        await asyncio.wait([task], timeout=0.75)
                        samples.append(sample())
                    inference = await task
                    total_ms = (monotonic() - started) * 1000
                    running = (await client.get(workload)).json()["status"] == "running"
                    peak_rss = max(
                        sum(x["rss_kib"] for x in r["processes"].values())
                        + r["postgresql_all_visible_rss_kib"]
                        for r in samples
                    )
                    results[phase] = {
                        "search_ms": search_ms,
                        "whole_probe_ms": total_ms,
                        "embedding_job_running_at_completion": running,
                        "peak_sampled_rss_kib": peak_rss,
                        "minimum_mem_available_kib": min(
                            r["host"]["MemAvailable_kib"] for r in samples
                        ),
                        "samples": samples,
                        "inference": inference,
                    }
                terminal = await status(client, workload, "succeeded")
                results["embedding_chunks"] = terminal["total_chunks"]
                results["model_cancel"] = cancel_probe(model, "cancelled")
                model.start(monotonic() + 20, lambda: None)
                results["model_timeout"] = cancel_probe(model, "model_deadline")
                results["nli_cancel"] = interrupt_verifier(verifier, "cancel")
                results["nli_timeout"] = interrupt_verifier(verifier, "timeout")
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
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--recipe", type=int, choices=(1, 2), required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh resource output path")
    model = NativeGenerator(
        Path(".cache/p3.1-r/evidoc-generate"),
        Path(".cache/p3.1/model/Qwen3-1.7B-Q8_0.gguf"),
        pin=QWEN3,
    )
    verifier = Verifier(Path(".cache/p2.3b/runtime/bin/python"), Path(".cache/p3.1-r/verifier"))
    try:
        result = asyncio.run(run(model, verifier, args.recipe))
        with args.output.open("x") as output:
            json.dump(result, output, ensure_ascii=False, indent=2)
            output.write("\n")
    finally:
        model.close()
        verifier.close()


if __name__ == "__main__":
    main()
