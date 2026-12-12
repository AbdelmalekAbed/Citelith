"""Immutable identity shared by the isolated runtime and business worker."""

PROFILE = "e5-small-qint8-v1"
REVISION = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
MODEL = "model_qint8_avx512_vnni.onnx"
ARTIFACTS = {
    MODEL: (118346824, "dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88"),
    "tokenizer.json": (
        17082730,
        "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
    ),
}
DIMENSION = 384
MAX_TOKENS = 512
MAX_WINDOWS = 16
MAX_VECTORS = 6144
MAX_CHUNKS = 1536
IPC_CHUNKS = 8
MAX_FRAME = 1024 * 1024
FRAME_SECONDS = 25
JOB_SECONDS = 300
