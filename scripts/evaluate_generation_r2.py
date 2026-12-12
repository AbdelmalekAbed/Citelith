"""Run the final, direct-only P3.1-R2 experiment on pinned fictional fixtures."""

import argparse
import asyncio
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import monotonic
from typing import Any

from evaluate_grounding_recovery import rows
from evidoc.generation.contract import validate
from evidoc.generation.direct import (
    DIRECT,
    DIRECT_COMPLETENESS,
    QWEN3_4B_INSTRUCT,
    require_consistent_fields,
    resolve_answer,
    verify_direct,
)
from evidoc.generation.native import GenerationError, NativeGenerator, NativeReply

CACHE = Path(".cache/p3.1-r2")
RECIPES = {1: DIRECT, 2: DIRECT_COMPLETENESS}
FIXTURES = [
    Path("evals/p3_1/feasibility/cases.json"),
    Path("evals/p3_1/feasibility/long-cases.json"),
    Path("evals/p3_1_r/capacity.json"),
    Path("evals/p3_1_r/acceptance.json"),
]
MAX_RSS_KIB = 4 * 1024**2


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def warm(model: NativeGenerator) -> float:
    started = monotonic()
    model.start(started + 25, lambda: None)
    return (monotonic() - started) * 1000


def snapshot() -> dict[str, int]:
    result = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith(("MemAvailable:", "SwapFree:")):
            name, value, _ = line.split()
            result[name[:-1] + "_kib"] = int(value)
    for line in Path("/proc/vmstat").read_text().splitlines():
        name, value = line.split()
        if name in {"pswpin", "pswpout", "oom_kill"}:
            result[name] = int(value)
    return result


def feasibility(model: NativeGenerator) -> dict[str, Any]:
    cold_ms = warm(model)
    question = "On which day is the fictional Vireo box inspected?"
    evidence = ["The fictional Vireo box is inspected every Thursday."]
    started = monotonic()
    reply = model.request(question, evidence, started + 45, lambda: None)
    assert isinstance(reply, NativeReply) and reply.peak_rss_kib <= MAX_RSS_KIB
    answer = verify_direct(reply.raw, question, evidence)
    elapsed_ms = (monotonic() - started) * 1000
    child = model.child
    try:
        model.request(question, ["word " * 2600], monotonic() + 10, lambda: None)
    except GenerationError as exc:
        assert str(exc) == "context_limit"
    else:
        raise AssertionError("oversize context must be refused")
    follow_up = model.request(question, evidence, monotonic() + 10, lambda: None, count_only=True)
    assert child is model.child and isinstance(follow_up, tuple)
    return {
        "cold_ms": cold_ms,
        "inference_ms": elapsed_ms,
        "question": question,
        "context": evidence,
        "native_model": asdict(reply),
        "answer": answer.model_dump(),
        "oversize_context": "rejected with same-process follow-up succeeding",
        "seal": "startup filesystem, socket, clone and exec denial probes passed",
    }


def run_case(model: NativeGenerator, case: dict[str, Any]) -> dict[str, Any]:
    question, evidence = case["question"], case["context"]
    result = dict(case)
    started = monotonic()
    try:
        reply = model.request(question, evidence, started + 45, lambda: None)
        assert isinstance(reply, NativeReply)
        result["native_model"] = asdict(reply)
        if reply.peak_rss_kib > MAX_RSS_KIB:
            raise GenerationError("resource_limit")
        structured = validate(reply.raw, evidence)
        result["structured"] = structured.model_dump()
        citations = resolve_answer(structured, evidence)
        result["citations"] = [[asdict(span) for span in claim] for claim in citations]
        require_consistent_fields(structured, question, citations)
        result["eligible"] = result["structured"]
    except GenerationError as exc:
        result["error"] = str(exc)
    result["round_trip_ms"] = (monotonic() - started) * 1000
    return result


async def contention(model: NativeGenerator) -> dict[str, Any]:
    from probe_generation_contention import measure

    last = snapshot()
    samples = [last]
    task = asyncio.create_task(measure(model))
    while not task.done():
        await asyncio.wait([task], timeout=0.75)
        samples.append(snapshot())
    result = await task
    result["host_samples"] = samples
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("feasibility", "regression", "contention"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--recipe", type=int, choices=RECIPES, default=1)
    parser.add_argument("--executable", type=Path, default=CACHE / "evidoc-generate")
    parser.add_argument(
        "--model", type=Path, default=CACHE / "Qwen_Qwen3-4B-Instruct-2507-Q4_K_M.gguf"
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh output path")
    model = NativeGenerator(
        args.executable,
        args.model,
        RECIPES[args.recipe],
        QWEN3_4B_INSTRUCT,
        repack=False,
    )
    try:
        with args.output.open("x", encoding="utf-8") as output:

            def emit(value: dict[str, Any]) -> None:
                print(json.dumps(value, ensure_ascii=False), file=output, flush=True)

            emit(
                {
                    "mode": args.mode,
                    "recipe": args.recipe,
                    "weight_sha256": model.pin.sha256,
                    "template_sha256": model.pin.template_sha256,
                    "native_binary_sha256": digest(args.executable),
                    "cpu_weight_repacking": model.repack,
                    "system_sha256": hashlib.sha256(model.system.encode()).hexdigest(),
                    "source_sha256": {str(path): digest(path) for path in FIXTURES},
                    "host_start": snapshot(),
                }
            )
            if args.mode == "regression":
                for index, case in enumerate(rows(FIXTURES)):
                    if index % 3 == 0:
                        model.close()
                        emit({"cold_ms": warm(model), "before_case": case["id"]})
                    result = run_case(model, case)
                    emit(result)
                    print(
                        case["id"], result.get("error") or result["eligible"]["status"], flush=True
                    )
            elif args.mode == "contention":
                emit(asyncio.run(contention(model)))
            else:
                emit(feasibility(model))
            emit({"host_finish": snapshot()})
    finally:
        model.close()


if __name__ == "__main__":
    main()
