"""Offline feasibility probe. Accept only the pinned model and use fictional input."""

import argparse
import ctypes
import errno
import hashlib
import json
import os
import resource
import socket
import statistics
import sys
from itertools import batched
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
MODEL = "model_qint8_avx512_vnni.onnx"
TOKENIZER = "tokenizer.json"
MAX_TOKENS = 512


def deny_network() -> None:
    # Install before native imports and threads. Children inherit the filter.
    library = ctypes.CDLL("libseccomp.so.2")
    library.seccomp_init.argtypes = [ctypes.c_uint32]
    library.seccomp_init.restype = ctypes.c_void_p
    library.seccomp_rule_add.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_int,
        ctypes.c_uint,
    ]
    library.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    library.seccomp_load.argtypes = [ctypes.c_void_p]
    library.seccomp_release.argtypes = [ctypes.c_void_p]
    allow = 0x7FFF0000
    deny = 0x00050000 | errno.EPERM
    policy = library.seccomp_init(allow)
    if not policy:
        raise RuntimeError("Cannot allocate network filter")
    try:
        for name in (b"socket", b"socketpair", b"io_uring_setup"):
            syscall = library.seccomp_syscall_resolve_name(name)
            if syscall < 0 or library.seccomp_rule_add(policy, deny, syscall, 0):
                raise RuntimeError("Cannot configure network filter")
        if library.seccomp_load(policy):
            raise RuntimeError("Cannot load network filter")
    finally:
        library.seccomp_release(policy)
    for family in (socket.AF_INET, socket.AF_INET6, socket.AF_UNIX):
        try:
            with socket.socket(family):
                raise RuntimeError("Network filter did not deny socket")
        except OSError as exc:
            if exc.errno != errno.EPERM:
                raise


def verified(root: Path, name: str) -> bytes:
    metadata = json.loads((HERE / "artifacts.json").read_text())["files"][name]
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(root / name, flags), "rb") as handle:
        raw = handle.read(metadata["bytes"] + 1)
    if len(raw) != metadata["bytes"] or hashlib.sha256(raw).hexdigest() != metadata["sha256"]:
        raise ValueError("Artifact verification failed")
    return raw


def encode_input(tokenizer: Any, body: str, prefix: str) -> Any:
    return tokenizer.encode(prefix + body, add_special_tokens=True)


def subwindows(tokenizer: Any, body: str) -> list[tuple[int, int, Any]]:
    prefix = "passage: "
    start = 0
    parts: list[tuple[int, int, Any]] = []
    while start < len(body):
        end = len(body)
        encoded = encode_input(tokenizer, body[start:end], prefix)
        if len(encoded.ids) > MAX_TOKENS:
            # Use a tentative token boundary with headroom, then verify the exact slice.
            boundary = max(right for _, right in encoded.offsets[:480])
            end = min(len(body) - 1, start + max(1, boundary - len(prefix)))
            while True:
                encoded = encode_input(tokenizer, body[start:end], prefix)
                if len(encoded.ids) <= MAX_TOKENS:
                    break
                end = start + (end - start) // 2
                if end <= start:
                    raise ValueError("No valid covering subwindow")
        parts.append((start, end, encoded))
        if len(parts) > 8:
            raise ValueError("Coverage amplification exceeded")
        start = end
    assert "".join(body[a:b] for a, b, _ in parts) == body
    return parts


def peak_kib() -> int:
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--threads", type=int, choices=(2, 4, 8, 12), default=4)
    parser.add_argument("--sample", action="store_true", help="Quick throughput calibration")
    parser.add_argument("--dense", action="store_true", help="Long ASCII identifier workload")
    args = parser.parse_args()

    deny_network()
    resource.setrlimit(resource.RLIMIT_AS, (3 * 1024**3, 3 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    import numpy as np
    import onnxruntime as ort  # type: ignore[import-untyped]
    from tokenizers import Tokenizer

    sys.path.insert(0, str(ROOT / "backend/src"))
    from evidoc.indexing.chunking import windows

    started = perf_counter()
    ort.disable_telemetry_events()
    tokenizer = Tokenizer.from_str(verified(args.model_dir, TOKENIZER).decode("utf-8"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = args.threads
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.enable_cpu_mem_arena = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.inter_op.allow_spinning", "0")
    options.log_severity_level = 3
    session = ort.InferenceSession(
        verified(args.model_dir, MODEL), sess_options=options, providers=["CPUExecutionProvider"]
    )
    startup = perf_counter() - started
    assert session.get_providers() == ["CPUExecutionProvider"]
    names = {item.name for item in session.get_inputs()}
    output_names = [item.name for item in session.get_outputs()]
    assert "last_hidden_state" in output_names

    def infer(encoded_rows: Any) -> Any:
        width = max(len(row.ids) for row in encoded_rows)
        assert width <= MAX_TOKENS
        ids = np.full((len(encoded_rows), width), 1, dtype=np.int64)
        mask = np.zeros_like(ids)
        for index, row in enumerate(encoded_rows):
            ids[index, : len(row.ids)] = row.ids
            mask[index, : len(row.ids)] = row.attention_mask
        inputs = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
        hidden = session.run(["last_hidden_state"], {name: inputs[name] for name in names})[0]
        assert hidden.shape == (*ids.shape, 384) and np.isfinite(hidden).all()
        pooled = (hidden * mask[:, :, None]).sum(axis=1) / mask.sum(axis=1)[:, None]
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        assert np.isfinite(norms).all() and (norms > 0).all()
        result = (pooled / norms).astype(np.float32)
        assert np.allclose(np.linalg.norm(result, axis=1), 1.0, rtol=0, atol=1e-6)
        return result

    with TemporaryDirectory() as directory:
        trial = Path(directory)
        try:
            verified(trial, TOKENIZER)
        except FileNotFoundError:
            pass
        else:
            raise AssertionError("Missing artifact passed")
        changed = bytearray(verified(args.model_dir, TOKENIZER))
        changed[-1] ^= 1
        (trial / TOKENIZER).write_bytes(changed)
        try:
            verified(trial, TOKENIZER)
        except ValueError:
            pass
        else:
            raise AssertionError("Corrupt same-size artifact passed")

    en = "Staff collect temporary badges from the east reception desk."
    fr = "Les visiteurs retirent leur badge temporaire à la réception est."
    bilingual = [
        encode_input(tokenizer, line, prefix)
        for line in (en, fr)
        for prefix in ("query: ", "passage: ")
    ]
    assert bilingual[0].ids != bilingual[1].ids and bilingual[2].ids != bilingual[3].ids
    assert all(row.special_tokens_mask[0] == row.special_tokens_mask[-1] == 1 for row in bilingual)
    first = infer(bilingual)
    repeat_delta = float(np.max(np.abs(first - infer(bilingual))))
    assert repeat_delta <= 1e-6
    prefix_deltas = [float(np.max(np.abs(first[i] - first[i + 1]))) for i in (0, 2)]
    assert min(prefix_deltas) > 1e-5

    stress = "🪪漢𐍈aé\u0301" * 160 + "TAIL"
    stress = stress[:996] + "TAIL"
    stress_whole = encode_input(tokenizer, stress, "passage: ")
    parts = subwindows(tokenizer, stress)
    assert len(stress_whole.ids) > MAX_TOKENS and len(parts) > 1
    assert parts[0][0] == 0 and parts[-1][1] == len(stress)
    assert all(left[1] == right[0] for left, right in zip(parts, parts[1:], strict=False))
    infer([encoded for _, _, encoded in parts])

    query_ms = []
    for i in range(20):
        begin = perf_counter()
        infer([encode_input(tokenizer, (en, fr)[i % 2], "query: ")])
        query_ms.append((perf_counter() - begin) * 1000)

    def document(codepoints: int) -> str:
        notes = (
            "A!b?C:d#E;f/G.h!J?k:M#n;P/q.r!S?t:U#v;W/x.y!Z?" * 3 if args.dense else en + " " + fr
        )
        entries = (
            f"Record {serial:05d}. {notes}" + ("\n" if serial % 3 == 2 else " ")
            for serial in range(codepoints // len(notes) + 1)
        )
        return "".join(entries)[:codepoints]

    sizes = (155, 108500, 962500) if not args.sample else (155, 27200)
    documents = []
    for size in sizes:
        body = document(size)
        assert len(body) == size
        assert len(body.encode()) <= 2 * 1024 * 1024 and body.count("\n") < 4096
        started = perf_counter()
        chunks = windows(body, [], "fixed")
        parts_per_chunk = [subwindows(tokenizer, chunk.text) for chunk in chunks]
        rows = [row for parts in parts_per_chunk for _, _, row in parts]
        tokenize = perf_counter() - started
        began = perf_counter()
        for batch in batched(rows, 8, strict=False):
            infer(batch)
        elapsed = perf_counter() - began
        record = {
            "canonical_codepoints": size,
            "input_utf8_bytes": len(body.encode()),
            "source_lines": body.count("\n") + 1,
            "lexical_chunks": len(chunks),
            "representations": len(rows),
            "max_tokens_with_prefix_and_specials": max(len(row.ids) for row in rows),
            "tokenization_and_window_seconds": tokenize,
            "inference_seconds": elapsed,
            "total_seconds": tokenize + elapsed,
            "process_peak_rss_kib": peak_kib(),
        }
        documents.append(record)
        print(json.dumps(record), flush=True)
    info = {
        "runtime": ort.__version__,
        "numpy": np.__version__,
        "provider": session.get_providers(),
        "input_names": sorted(names),
        "output_names": output_names,
        "startup_seconds": startup,
        "cpu_threads": args.threads,
        "batch_size": 8,
        "workload": "identifier_dense" if args.dense else "bilingual_prose",
        "network_socket_filter_passed": True,
        "missing_artifact_rejected": True,
        "corrupt_artifact_rejected": True,
        "vector_dimensions": int(first.shape[1]),
        "finite_nonzero_unit_norm": True,
        "repeat_max_abs_delta": repeat_delta,
        "query_passage_max_abs_deltas_en_fr": prefix_deltas,
        "stress_chunk_codepoints": len(stress),
        "stress_full_tokens_with_prefix_and_specials": len(stress_whole.ids),
        "stress_subwindows": [
            {"start": a, "end": b, "tokens": len(row.ids)} for a, b, row in parts
        ],
        "warm_query_ms": {
            "samples": query_ms,
            "median": statistics.median(query_ms),
            "p95_nearest_rank": sorted(query_ms)[18],
        },
        "documents": documents,
        "process_peak_rss_kib": peak_kib(),
    }
    with args.output.open("x") as handle:
        handle.write(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    main()
