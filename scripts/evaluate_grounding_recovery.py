"""Run the P3.1-R local probes on repository-owned fictional fixtures."""

import argparse
import hashlib
import json
from collections.abc import Iterator
from dataclasses import asdict
from itertools import batched
from pathlib import Path
from time import monotonic
from typing import Any

from evidoc.generation.contract import validate
from evidoc.generation.native import QWEN3, GenerationError, NativeGenerator, NativeReply
from evidoc.generation.nli import ARTIFACTS, Verifier
from evidoc.generation.recovery import RECIPES, generations, semantic_check

ROOT = Path("evals/p3_1_r")
ORIGINAL = Path("evals/p3_1/feasibility")


def noop() -> None:
    pass


def rows(paths: list[Path]) -> Iterator[dict[str, Any]]:
    for path in paths:
        for row in json.loads(path.read_text())["questions"]:
            if row.get("context_builder") == "p31_capacity_question":
                row["context"] = [
                    "The fictional Juniper cart is checked on Tuesday.\n" + "word " * 1940
                ]
            yield row


def calibration(verifier: Verifier, path: Path) -> dict[str, Any]:
    questions = json.loads(path.read_text())["pairs"]
    started = monotonic()
    verifier.start(started + 20, noop)
    cold_ms = (monotonic() - started) * 1000
    outcomes = []
    peak = 0
    for batch in batched(questions, 12, strict=False):
        started = monotonic()
        scores = verifier.classify(
            [(x["premise"], x["hypothesis"]) for x in batch], started + 20, noop
        )
        peak = max(peak, scores.peak_rss_kib)
        for item, score in zip(batch, scores.scores, strict=True):
            outcomes.append(
                {
                    **item,
                    "score": asdict(score) if score else None,
                    "label": score.label if score else "over_limit",
                }
            )
    grid = []
    for threshold in (0.80, 0.90, 0.95, 0.98, 0.99, 0.999):
        accepted = [
            row
            for row in outcomes
            if row["label"] == "entailment" and row["score"]["entailment"] >= threshold
        ]
        grid.append(
            {
                "threshold": threshold,
                "true_accept": sum(x["expected"] == "entailment" for x in accepted),
                "false_accept": sum(x["expected"] != "entailment" for x in accepted),
            }
        )
    usable = [item for item in grid if item["false_accept"] == 0 and item["true_accept"] > 0]
    selected = max(usable, key=lambda item: (item["true_accept"], -item["threshold"]), default=None)
    return {
        "pairs": outcomes,
        "startup_ms": cold_ms,
        "peak_rss_kib": peak,
        "grid": grid,
        "selected": selected,
        "source_sha256": digest(path),
    }


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def measure(
    fixture: dict[str, Any],
    model: NativeGenerator,
    verifier: Verifier,
    threshold: float,
    direct: bool,
    recipe: int,
) -> dict[str, Any]:
    question, evidence = fixture["question"], fixture["context"]
    record: dict[str, Any] = {**fixture}
    if direct:
        started = monotonic()
        baseline: dict[str, Any] = {}
        try:
            reply = model.request(question, evidence, started + 45, noop)
            assert isinstance(reply, NativeReply)
            baseline["model"] = asdict(reply)
            baseline["answer"] = validate(reply.raw, evidence).model_dump()
        except GenerationError as exc:
            baseline["error"] = str(exc)
        baseline["milliseconds"] = (monotonic() - started) * 1000
        record["direct"] = baseline
    started = monotonic()
    deadline = started + 45
    try:
        candidate = generations(model, question, evidence, deadline, noop, record, recipe=recipe)
        record["evidence_first"] = candidate.model_dump()
        record["status"] = semantic_check(
            candidate,
            question,
            evidence,
            verifier,
            threshold,
            deadline,
            noop,
            record,
        )
        if record["status"] in ("answered", "conflicting_evidence"):
            record["released_in_offline_harness"] = candidate.model_dump()
    except GenerationError as exc:
        code = str(exc)
        record["error"] = code
        record["status"] = (
            "semantic_validation_failed"
            if code
            in {
                "citation_range",
                "generation_validation",
                "question_coverage",
            }
            else "inference_service_failure"
        )
    record["milliseconds"] = (monotonic() - started) * 1000
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("calibration", "regression", "fresh"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=0.98)
    parser.add_argument("--recipe", type=int, choices=RECIPES, default=1)
    parser.add_argument("--direct", action="store_true")
    parser.add_argument("--executable", type=Path, default=Path(".cache/p3.1-r/evidoc-generate"))
    parser.add_argument(
        "--model", type=Path, default=Path(".cache/p3.1/model/Qwen3-1.7B-Q8_0.gguf")
    )
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file")
    verifier = Verifier(Path(".cache/p2.3b/runtime/bin/python"), Path(".cache/p3.1-r/verifier"))
    if args.mode == "calibration":
        try:
            result = calibration(verifier, ROOT / "calibration.json")
            with args.output.open("x") as output:
                json.dump(result, output, ensure_ascii=False, indent=2)
                output.write("\n")
            print(result["grid"], flush=True)
        finally:
            verifier.close()
        return
    paths = (
        [ROOT / "acceptance.json"]
        if args.mode == "fresh"
        else [
            ORIGINAL / "cases.json",
            ORIGINAL / "long-cases.json",
            ROOT / "capacity.json",
        ]
    )
    if args.mode == "fresh":
        pin = json.loads((ROOT / "freeze.json").read_text())
        if (
            (args.threshold, args.recipe, args.direct)
            != (pin["threshold"], pin["recipe"], pin["direct"])
            or digest(args.executable) != pin["native_binary"]
            or any(digest(Path(path)) != expected for path, expected in pin["files"].items())
        ):
            parser.error("Fresh configuration or artifacts differ from the frozen checkpoint")
    with args.output.open("x") as output:

        def emit(value: dict[str, Any]) -> None:
            print(json.dumps(value, ensure_ascii=False), file=output, flush=True)

        emit(
            {
                "mode": args.mode,
                "threshold": args.threshold,
                "recipe": args.recipe,
                "model": QWEN3.sha256,
                "native_binary": digest(args.executable),
                "sources": {str(p): digest(p) for p in paths},
                "prompts": [hashlib.sha256(p.encode()).hexdigest() for p in RECIPES[args.recipe]],
                "verifier": ARTIFACTS,
                "direct": args.direct,
            }
        )
        model = NativeGenerator(args.executable, args.model, pin=QWEN3)
        try:
            started = monotonic()
            verifier.start(started + 20, noop)
            verifier_ms = (monotonic() - started) * 1000
            for index, row in enumerate(rows(paths)):
                # The child has a fixed cumulative CPU rlimit, independent of requests.
                if index % 4 == 0:
                    model.close()
                    started = monotonic()
                    model.start(started + 20, noop)
                    emit(
                        {
                            "model_cold_ms": (monotonic() - started) * 1000,
                            "at_case": row["id"],
                            "verifier_cold_ms": verifier_ms if index == 0 else None,
                        }
                    )
                result = measure(row, model, verifier, args.threshold, args.direct, args.recipe)
                emit(result)
                print(row["id"], result["status"], flush=True)
        finally:
            model.close()
            verifier.close()


if __name__ == "__main__":
    main()
