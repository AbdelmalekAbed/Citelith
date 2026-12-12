"""Inference-only subprocess. Receive premise pairs only after the seccomp probes pass."""

import hashlib
import importlib
import json
import os
import resource
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evidoc.embeddings.child import send  # noqa: E402
from evidoc.embeddings.isolation import bootstrap, probe, seal  # noqa: E402
from evidoc.generation.native import MAX_FRAME  # noqa: E402
from evidoc.generation.nli import ARTIFACTS, MAX_PAIRS, MAX_TOKENS, PROFILE  # noqa: E402


def verified(root: Path, name: str) -> bytes:
    length, digest = ARTIFACTS[name]
    with os.fdopen(os.open(root / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as file:
        if not stat.S_ISREG(os.fstat(file.fileno()).st_mode):
            raise ValueError("Invalid verifier artifact")
        data = file.read(length + 1)
    if len(data) != length or hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Invalid verifier artifact")
    return data


def run(root: Path, parent: int) -> None:
    bootstrap(parent)
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    np = importlib.import_module("numpy")
    ort = importlib.import_module("onnxruntime")
    tokenizers = importlib.import_module("tokenizers")
    if (ort.__version__, tokenizers.__version__, np.__version__) != ("1.32.0", "0.23.3", "2.5.5"):
        raise ValueError("Verifier runtime version")
    ort.disable_telemetry_events()
    tokenizer = tokenizers.Tokenizer.from_str(verified(root, "tokenizer.json").decode())
    tokenizer.no_truncation()
    tokenizer.no_padding()
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    options.enable_cpu_mem_arena = False
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.inter_op.allow_spinning", "0")
    options.log_severity_level = 3
    session = ort.InferenceSession(
        verified(root, "model_quantized.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    names = {value.name for value in session.get_inputs()}
    if (
        session.get_providers() != ["CPUExecutionProvider"]
        or not {"input_ids", "attention_mask"}
        <= names
        <= {
            "input_ids",
            "attention_mask",
            "token_type_ids",
        }
        or [value.name for value in session.get_outputs()] != ["logits"]
    ):
        raise ValueError("Verifier model contract")

    def classify(premise: str, hypothesis: str) -> list[float | int] | None:
        pair = tokenizer.encode(premise, hypothesis, add_special_tokens=True)
        if not 1 <= len(pair.ids) <= MAX_TOKENS:
            return None
        tensors = {
            "input_ids": pair.ids,
            "attention_mask": pair.attention_mask,
            "token_type_ids": pair.type_ids,
        }
        (logits,) = session.run(
            ["logits"], {name: np.asarray([tensors[name]], dtype=np.int64) for name in names}
        )
        if logits.shape != (1, 3) or not np.isfinite(logits).all():
            raise ValueError("Verifier logits")
        normalized = np.exp(logits[0].astype("float64") - logits.max())
        return [*(normalized / normalized.sum()).tolist(), len(pair.ids)]

    classify("The room is closed.", "The room is closed.")
    seal()
    probe()
    send({"ready": PROFILE, "isolated": True})
    pipe = sys.stdin.buffer
    while header := pipe.read(4):
        size = int.from_bytes(header)
        if len(header) != 4 or not 1 <= size <= MAX_FRAME:
            raise ValueError("Verifier frame")
        payload = pipe.read(size)
        rows = json.loads(payload)
        if len(payload) != size or not isinstance(rows, list) or not 1 <= len(rows) <= MAX_PAIRS:
            raise ValueError("Verifier pairs")
        scores = []
        for pair in rows:
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or not all(isinstance(text, str) and 0 < len(text) <= 16000 for text in pair)
            ):
                raise ValueError("Verifier pair")
            scores.append(classify(*pair))
        send({"scores": scores, "peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]), int(sys.argv[2]))
    except BaseException:
        os._exit(70)
