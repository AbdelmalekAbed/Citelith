# P3.1 offline generation feasibility

The follow-up P3.1-R experiment reused this runtime for two-stage evidence selection and a separate ONNX verifier. Reproduction, frozen settings and actual results are documented in the [recovery report](reports/P3.1-R-grounding-recovery-report.md).

P3.1-R2 reused the runtime for the final direct Qwen3-4B experiment. The [final recovery report](reports/P3.1-R2-local-generation-report.md) records the model pin, the no-repack CPU setting and the blocked partial-evidence gate.

The probe accepts only pinned local weights and fictional test inputs. `create_app` does not load it. Start the probe explicitly from the repository root. No API configuration, server endpoint, automatic artifact provisioning or browser state is involved.

## Local artifact and CPU build

The primary artifact is the publisher's [Qwen2.5 1.5B Instruct GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/blob/91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf), Apache-2.0, 1,117,320,736 bytes. Its SHA-256 is `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`. The optional second profile is the publisher's [Qwen3 1.7B Q8_0 GGUF](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF/blob/90862c4b9d2787eaed51d12237eafdfe7c5f6077/Qwen3-1.7B-Q8_0.gguf), Apache-2.0, 1,834,426,016 bytes, SHA-256 `061b54daade076b5d3362dac252678d17da8c68f07560be70818cace6590cb1a`. Its assistant prefix implements the publisher's hard non-thinking switch. Provision only the model you intend to test. [Qwen3 non-thinking documentation](https://huggingface.co/Qwen/Qwen3-1.7B/blob/d725c74310cdd265b5bc7208124d0b0be61261bc/README.md)

The host needs Linux x86-64, a C++17 compiler, CMake, Git and `libseccomp.so.2`. The runtime is [llama.cpp v1.1.1](https://github.com/ggml-org/llama.cpp/releases/tag/v1.1.1), MIT, pinned to `1579b02545274244eb159d204218d8dfab37baf0`. The native CPU build is host-specific. On a fresh checkout:

```bash
mkdir -p .cache/p3.1/model
git init .cache/p3.1/llama-source
git -C .cache/p3.1/llama-source fetch --depth=1 https://github.com/ggml-org/llama.cpp.git 1579b02545274244eb159d204218d8dfab37baf0
git -C .cache/p3.1/llama-source checkout --detach 1579b02545274244eb159d204218d8dfab37baf0
cmake -S .cache/p3.1/llama-source -B .cache/p3.1/llama-build \
  -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DLLAMA_BUILD_COMMON=OFF \
  -DLLAMA_BUILD_SERVER=OFF -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_TOOLS=OFF \
  -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_CURL=OFF -DGGML_OPENMP=OFF -DGGML_RPC=OFF \
  -DGGML_CUDA=OFF -DGGML_VULKAN=OFF -DGGML_NATIVE=ON
cmake --build .cache/p3.1/llama-build --target llama -j4
g++ -std=c++17 -O2 -Wall -Wextra -Werror \
  -I.cache/p3.1/llama-source/include -I.cache/p3.1/llama-source/ggml/include \
  -c backend/native/generation.cpp -o .cache/p3.1/generation.o
g++ .cache/p3.1/generation.o -Wl,--start-group \
  .cache/p3.1/llama-build/src/libllama.a .cache/p3.1/llama-build/ggml/src/libggml.a \
  .cache/p3.1/llama-build/ggml/src/libggml-cpu.a \
  .cache/p3.1/llama-build/ggml/src/libggml-base.a -Wl,--end-group \
  -pthread -ldl -l:libseccomp.so.2 -o .cache/p3.1/evidoc-generate
```

Download the chosen artifact from its pinned publisher link using its Download action and save it under `.cache/p3.1/model/`. Verify `sha256sum` and the size above first. The broker independently checks both and the embedded chat-template digest before sending any question. It rejects symlinks at the weight-file leaf. Keep the runtime and the weight file under trusted local ownership because the model is memory mapped after the digest check. No uploaded file should enter this loader. [Relevant upstream model-loader advisories](https://github.com/ggml-org/llama.cpp/security/advisories)

## Fictional offline probes

```bash
.venv/bin/python scripts/probe_generation.py --profile qwen25 --recipe 1 \
  --executable .cache/p3.1/evidoc-generate \
  --model .cache/p3.1/model/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --output .cache/p3.1/qwen25-reproduction.json
```

Use a fresh output path each time. The same 11 development cases are used by default. The output includes fictional input and output, usage, artifact fingerprints and structural checks. Use `--recipe 2` or `--recipe 3` to reproduce the other prompt trials. Use `--profile qwen3` with the corresponding pinned file for the fallback. Exit zero means all probe attempts and the context-limit check were recorded. Model errors and semantic failures are recorded per case. Judge them separately from the process exit code.

The process uses anonymous pipes, an empty environment and a bounded model-file descriptor. It denies socket creation before loading the model. After warmup it closes the model descriptor, checks remaining descriptors, and installs a default-deny seccomp filter across its four inference threads. Readiness requires actual filesystem, socket, child-creation and command-execution denials. It clears the KV cache between requests. The parent kills and reaps the child on cancellation, deadline or a transport error. Browser integration, global user admission and final session and source checks sit outside this offline probe.

Use the existing [recorded fixture workflow](setup.md#p23b2-local-passage-retrieval) for the optional contention probe. Create the fixture, run the command below from a terminal with local PostgreSQL access, and drop the fixture through its guarded `drop` command. The probe starts and stops its own E5 worker and uses only temporary fixture files and the recorded database. Treat process RSS sums as observations that can double-count shared pages.

```bash
.venv/bin/python scripts/probe_generation_contention.py \
  --executable .cache/p3.1/evidoc-generate \
  --model .cache/p3.1/model/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --output .cache/p3.1/contention-reproduction.json
```
