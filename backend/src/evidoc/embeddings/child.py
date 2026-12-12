"""Reusable pinned CPU process. The IPC protocol carries bounded fictional or tenant chunks."""

import base64
import hashlib
import importlib
import json
import os
import resource
import stat
import sys
from itertools import batched
from pathlib import Path
from time import monotonic
from typing import Any

# The inference-only venv deliberately contains no application dependencies.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evidoc.embeddings.coverage import Encoded, cover  # noqa: E402
from evidoc.embeddings.isolation import bootstrap, probe, seal  # noqa: E402
from evidoc.embeddings.profile import (  # noqa: E402
    ARTIFACTS,
    DIMENSION,
    IPC_CHUNKS,
    MAX_FRAME,
    MAX_TOKENS,
    MODEL,
    PROFILE,
)
from evidoc.embeddings.query_protocol import valid_query  # noqa: E402


def verified(root: Path, name: str) -> bytes:
    length, digest = ARTIFACTS[name]
    with os.fdopen(os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise ValueError("Invalid artifact")
        data = f.read(length + 1)
    if len(data) != length or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Invalid artifact")
    return data


def send(value: dict[str, object]) -> None:
    raw = json.dumps(value, separators=(",", ":"), allow_nan=False).encode()
    if len(raw) > MAX_FRAME:
        raise ValueError("Oversized reply")
    sys.stdout.buffer.write(len(raw).to_bytes(4) + raw)
    sys.stdout.buffer.flush()


def run(root: Path, threads: int, parent: int) -> None:
    bootstrap(parent)
    np = importlib.import_module("numpy")
    ort = importlib.import_module("onnxruntime")
    tokenizers = importlib.import_module("tokenizers")
    if (ort.__version__, tokenizers.__version__, np.__version__) != ("1.32.0", "0.23.3", "2.5.5"):
        raise ValueError("Runtime version does not match the pinned profile")
    ort.disable_telemetry_events()
    tokenizer = tokenizers.Tokenizer.from_str(verified(root, "tokenizer.json").decode())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    if tokenizer.token_to_id("<pad>") != 1:
        raise ValueError("Unexpected padding configuration")
    options = ort.SessionOptions()
    options.intra_op_num_threads = threads
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.enable_cpu_mem_arena = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.inter_op.allow_spinning", "0")
    options.log_severity_level = 3
    session = ort.InferenceSession(
        verified(root, MODEL), sess_options=options, providers=["CPUExecutionProvider"]
    )
    if session.get_providers() != ["CPUExecutionProvider"]:
        raise RuntimeError("Unexpected provider")
    seal()
    probe()
    send({"ready": PROFILE, "isolated": True})

    def encode(value: str) -> Encoded:
        result = tokenizer.encode(value, add_special_tokens=True)
        return Encoded(result.ids, result.offsets)

    def infer(batch: tuple[list[int], ...]) -> Any:
        width = max(map(len, batch))
        token_ids = np.full((len(batch), width), 1, dtype=np.int64)
        mask = np.zeros_like(token_ids)
        for i, ids in enumerate(batch):
            token_ids[i, : len(ids)] = ids
            mask[i, : len(ids)] = 1
        (hidden,) = session.run(
            ["last_hidden_state"],
            {
                "input_ids": token_ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(token_ids),
            },
        )
        if hidden.shape != (len(batch), width, DIMENSION):
            raise ValueError("Unexpected vector shape")
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1)[:, None]
        norm = np.linalg.norm(pooled, axis=1, keepdims=True)
        if not np.isfinite(norm).all() or (norm <= 0).any():
            raise ValueError("Invalid model output")
        return (pooled / norm).astype("<f4")

    inp = sys.stdin.buffer
    while header := inp.read(4):
        size = int.from_bytes(header)
        if len(header) != 4 or not 0 < size <= MAX_FRAME:
            raise ValueError("Invalid request frame")
        data = json.loads(inp.read(size))
        if data == {"fictional_query_probe": True}:
            started = monotonic()
            ids = encode("query: where are visitor badges collected?").ids
            infer((ids,))
            send({"seconds": monotonic() - started})
            continue
        if isinstance(data, dict) and set(data) == {"query"}:
            value = data["query"]
            if not isinstance(value, str) or not valid_query(value):
                send({"error": "invalid_query"})
                continue
            started = monotonic()
            ids = encode("query: " + value).ids
            if not 1 <= len(ids) <= MAX_TOKENS:
                send({"error": "invalid_query"})
                continue
            vector = infer((ids,))[0]
            if not np.isfinite(vector).all():
                raise ValueError("Invalid query vector")
            send({"vector": vector.tolist(), "encode_ms": (monotonic() - started) * 1000})
            continue
        if (
            not isinstance(data, list)
            or not 1 <= len(data) <= IPC_CHUNKS
            or any(not isinstance(body, str) or not 1 <= len(body) <= 1000 for body in data)
        ):
            raise ValueError("Invalid chunk batch")
        start = monotonic()
        try:
            ranges = [cover(body, encode) for body in data]
        except ValueError:
            send({"error": "coverage_limit"})
            continue
        tokenization = monotonic() - start
        embeddings = []
        start = monotonic()
        for rows in batched(
            (row[2] for chunk in ranges for row in chunk), IPC_CHUNKS, strict=False
        ):
            embeddings.extend(infer(rows))
        inference = monotonic() - start
        outputs = iter(embeddings)
        send(
            {
                "chunks": [
                    [
                        [left, right, base64.b64encode(next(outputs).tobytes()).decode("ascii")]
                        for left, right, _ in chunk
                    ]
                    for chunk in ranges
                ],
                "tokenization_seconds": tokenization,
                "inference_seconds": inference,
                "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        )


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]))
    except BaseException:
        # Never include model, user content or native exception strings in diagnostics.
        os._exit(70)
