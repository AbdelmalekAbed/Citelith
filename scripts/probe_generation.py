"""Offline fictional P3.1 feasibility gate, without API enablement or private data."""

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.generation.contract import validate
from evidoc.generation.native import (
    QWEN3,
    QWEN25,
    SYSTEM,
    SYSTEM_V2,
    SYSTEM_V3,
    GenerationError,
    NativeGenerator,
    NativeReply,
)

CASES = Path("evals/p3_1/feasibility/cases.json")
LONG_CASES = Path("evals/p3_1/feasibility/long-cases.json")


def probe(generator: NativeGenerator, cases: Path) -> dict[str, Any]:
    source = cases.read_bytes()
    fixture = json.loads(source)
    started = monotonic()
    generator.start(started + 25, lambda: None)
    cold_ms = (monotonic() - started) * 1000
    outcomes = []
    for row in fixture["questions"]:
        question, evidence = row["question"], row["context"]
        start = monotonic()
        result: dict[str, Any] = {
            "id": row["id"],
            "question": question,
            "evidence": evidence,
            "expected_status": row["expected_status"],
            "expected_facts": row["expected_facts"],
            "required_sources": row["required_sources"],
        }
        try:
            reply = generator.request(question, evidence, start + 45, lambda: None)
            assert isinstance(reply, NativeReply)
            result["usage"] = {key: value for key, value in asdict(reply).items() if key != "raw"}
            result["fictional_model_output"] = reply.raw
            answer = validate(reply.raw, evidence)
            result["validated"] = answer.model_dump()
            result["status_matches"] = answer.status == row["expected_status"]
            supplied = {ref.evidence_id for item in answer.claims for ref in item.evidence}
            result["required_sources_covered"] = set(row["required_sources"]) <= supplied
        except GenerationError as error:
            result["error"] = str(error)
        result["round_trip_ms"] = (monotonic() - start) * 1000
        outcomes.append(result)
        print(row["id"], result.get("error", result.get("validated", {}).get("status")), flush=True)

    child = generator.child
    try:
        generator.request(
            "What does this fictional text say?",
            ["word word word " * 900],
            monotonic() + 45,
            lambda: None,
        )
    except GenerationError as error:
        if str(error) != "context_limit":
            raise
    else:
        raise RuntimeError("Expected native context rejection")
    count = generator.request(
        "What does this say?", ["Two."], monotonic() + 2, lambda: None, count_only=True
    )
    if generator.child is not child or not isinstance(count, tuple):
        raise RuntimeError("Expected token counting in the same process after context rejection")

    return {
        "source_file": str(cases),
        "case_hash": hashlib.sha256(source).hexdigest(),
        "system_hash": hashlib.sha256(generator.system.encode()).hexdigest(),
        "model_sha256": generator.pin.sha256,
        "template_sha256": generator.template_sha256,
        "executable_sha256": hashlib.sha256(generator.executable.read_bytes()).hexdigest(),
        "cold_ms_including_artifact_verification_and_warmup": cold_ms,
        "native_probe": "filesystem, socket, clone and exec denied before ready",
        "oversize_context": "rejected",
        "cases": outcomes,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cases", type=Path, choices=(CASES, LONG_CASES), default=CASES)
    parser.add_argument("--profile", choices=("qwen25", "qwen3"), default="qwen25")
    recipes = (SYSTEM, SYSTEM_V2, SYSTEM_V3)
    parser.add_argument("--recipe", choices=range(1, len(recipes) + 1), default=1, type=int)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh evidence file")
    pin = QWEN25 if args.profile == "qwen25" else QWEN3
    generator = NativeGenerator(args.executable, args.model, recipes[args.recipe - 1], pin)
    try:
        result = probe(generator, args.cases)
        with args.output.open("x", encoding="utf-8") as file:
            json.dump(result, file, ensure_ascii=False, indent=2)
            file.write("\n")
    finally:
        generator.close()


if __name__ == "__main__":
    main()
