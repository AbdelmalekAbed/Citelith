# Reproduce the P2.3b feasibility decision

This probe runs independently of the application. It uses fictional text and only two pinned public model files. Run the download and installation steps explicitly from the repository root on a Linux x86-64 host with Python 3.13, compatible glibc, uv, curl and libseccomp. Verified configurations and observed results are in the [P2.3b report](reports/P2.3b-semantic-hybrid-report.md).

```bash
set -eu
umask 077
mkdir -p .cache/p2.3b/models/e5-small
.venv/bin/python -m venv --without-pip .cache/p2.3b/runtime
UV_CACHE_DIR="$PWD/.cache/p2.3b/uv" .cache/bin/uv pip sync \
  --only-binary :all: --require-hashes \
  --python .cache/p2.3b/runtime/bin/python evals/p2_3b/feasibility/runtime.txt
UV_CACHE_DIR="$PWD/.cache/p2.3b/uv" .cache/bin/uv pip check \
  --python .cache/p2.3b/runtime/bin/python
revision=614241f622f53c4eeff9890bdc4f31cfecc418b3
destination=.cache/p2.3b/models/e5-small
for artifact in model_qint8_avx512_vnni.onnx tokenizer.json; do
  curl --fail --location --silent --show-error --retry 2 --max-time 100 \
    "https://huggingface.co/intfloat/multilingual-e5-small/resolve/$revision/onnx/$artifact" \
    -o "$destination/$artifact.part"
done
(
  cd "$destination"
  sha256sum --check <<'HASHES'
dd476dd0c2514e9b9be83aeb3853fac0763e0bdf4a71645407587d77c48a2d88  model_qint8_avx512_vnni.onnx.part
0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39  tokenizer.json.part
HASHES
  mv -- model_qint8_avx512_vnni.onnx.part model_qint8_avx512_vnni.onnx
  mv -- tokenizer.json.part tokenizer.json
)
```

Run with a clean environment. The probe checks both hashes immediately before load, disables tokenizer truncation and uses the CPU provider. Linux seccomp denies IPv4, IPv6 and Unix socket creation before native libraries load. The probe sets a 3 GiB virtual address-space limit and the shell command sets a wall-clock timeout. The resource budget is assessed on resident memory. The library can emit a local telemetry identifier initialization warning even when the process has no usable network transport. Choose a fresh output filename for each run.

```bash
timeout 240s env -i PATH=/usr/bin:/bin TOKENIZERS_PARALLELISM=false \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 \
  .cache/p2.3b/runtime/bin/python -I evals/p2_3b/feasibility/probe.py \
  --model-dir .cache/p2.3b/models/e5-small \
  --output .cache/p2.3b/prose-reproduction.json --threads 12

timeout 240s env -i PATH=/usr/bin:/bin TOKENIZERS_PARALLELISM=false \
  OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 HF_HUB_OFFLINE=1 \
  .cache/p2.3b/runtime/bin/python -I evals/p2_3b/feasibility/probe.py \
  --model-dir .cache/p2.3b/models/e5-small \
  --output .cache/p2.3b/dense-reproduction.json --threads 12 --dense
```

The model and optional environment live under ignored .cache/p2.3b/. A run produces one JSON summary for three document sizes and 20 short queries. It reports inference and tokenization time separately. A missing or altered artifact fails before it can be used. A future real-model CI job would require provisioned pinned files, compatible Linux CPU wheels and seccomp. The current workflow has no semantic acceptance job because P2.3b stopped at the lifecycle gate. Remote Actions were not run.
