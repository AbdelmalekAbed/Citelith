# Citelith third-party inventory

Source-only scope, based on the P5.2d.1 provenance review of `3fdebf9`. The tables reproduce that review’s published metadata. They do not establish redistribution rights for binaries or models. The local distribution rename leaves external versions unchanged. See [notices](../THIRD_PARTY_NOTICES.md).

## Software and build inputs

| Component | Source and version | Published license |
|---|---|---|
| Python packages (66 names, 72 versions) in `uv.lock`, `spikes/p1a2/uv.lock`, `evals/p2_3b/feasibility/runtime.txt` | PyPI, exact locked versions | Mostly MIT, BSD, Apache-2.0, ISC, PSF, Unlicense. Exceptions below |
| · psycopg, psycopg-binary 3.3.9 | PyPI | LGPL-3.0-only |
| · pathspec 1.1.1 (development), tqdm 4.70.1 (model environment) | PyPI | pathspec uses MPL-2.0. tqdm lists MPL-2.0 and MIT |
| · numpy 2.5.5, greenlet 3.5.6 | PyPI | Compound permissive terms |
| npm production packages: react, react-dom, scheduler | `package-lock.json` | MIT |
| npm development packages (173 entries) | `package-lock.json` | Mostly MIT and Apache-2.0. lightningcss (12 entries) is MPL-2.0 |
| Database image `pgvector/pgvector:0.8.7-pg18-bookworm` | Pinned digest | pgvector uses the PostgreSQL license. The image's Debian packages were not reviewed |
| CPython 3.13.18, Expat 2.7.4, libffi 3.5.2 | `scripts/build_parser_python.sh`, pinned versions | PSF license and permissive license texts in the official repositories |
| libseccomp | System library | LGPL-2.1 |
| CI actions: checkout, setup-node, setup-uv | Pinned commits | MIT on their current main branches. Pinned commits not checked separately |

`spikes/p1a/requirements-*.in` repeat packages already covered, except SQLAlchemy 2.1.8, which was a diagnostic pin and was not looked up.

### Models, all external and absent from the repository

Recorded SHA-256 values were matched to the publishers' file listings. No weights were read or downloaded.

| Use | Publisher file | Match | Published license |
|---|---|---|---|
| Discovery | `intfloat/multilingual-e5-small` at `614241f622f5…`, quantized ONNX and tokenizer | Both files | MIT |
| P3.1 | `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, q4_k_m | Exact | Apache-2.0 |
| P3.1, P3.1-R | `Qwen/Qwen3-1.7B-GGUF` at `90862c4b9d27…`, Q8_0 | Exact | Apache-2.0 |
| P3.1-R2 | `bartowski/Qwen_Qwen3-4B-Instruct-2507-GGUF`, Q4_K_M | Exact | None declared on the conversion page. Base model and embedded file metadata say Apache-2.0 |
| P3.1-R verifier | `MoritzLaurer/mDeBERTa-v3-base-mnli-xnli`, quantized ONNX and tokenizer | Both files | MIT |
| Generation runtime | `ggml-org/llama.cpp` at `1579b0254527…` | Commit in P3.1 record | MIT |

A file with the same digest may also exist elsewhere, so the matches show identical content, not the actual download route. Training-data terms were not reviewed.

## Project assets and boundaries

The owner confirmed independent origin and approved MIT for eligible original material. The review covered 70 fictional corpus files, the character-map PDF fixture, 32 generated charts, two historical screenshots and the original icon. The current logo and favicon use inline geometric paths. No external font or image is embedded in those marks.

The native generation source calls llama.cpp and libseccomp. Compiled distribution is outside this review. The historical generation assessments include model outputs. No rights in the models themselves are granted here. Recheck suppliers, versions and notices before changing distribution scope.
