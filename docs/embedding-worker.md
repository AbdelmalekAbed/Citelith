# Local embedding worker

Generate embeddings from a completed lexical index by opening the document and choosing **Generate embeddings**. Owners and Admins can enqueue, cancel and explicitly retry. Members can inspect the current state. The POST acknowledges durable intent with 202 and no inference wait. The status shows actual chunks processed and model availability. It reports no percentage or estimate. Conflicting uses of an idempotency key and nonretryable jobs return 409. Full queue returns 429. Existing authorization and CSRF rules apply. The lexical search remains independent of the worker.

The base path is /api/v1/workspaces/{workspace}/documents/{document}/versions/{version}/embeddings. GET reads status. POST on that path enqueues an empty-body request with a UUID Idempotency-Key. POST on /retry accepts the same header convention for a distinct explicit retry. POST on /cancel is an idempotent empty-body action. The authenticated browser supplies the existing CSRF header for each POST. Status returns 404 for an inaccessible source and 409 until a current lexical index is available.

## Provision and operate

Run from the repository root. Use the same configured PostgreSQL server and existing privileges for the offline provisioning and migration. Use the hash-locked runtime and public artifacts already provisioned by the feasibility probe, or provision them explicitly. The operator supplies a trusted inference interpreter and model directory. The application never invokes the provisioning script. [Model provisioning](embedding-feasibility.md)

```bash
.venv/bin/python scripts/provision_embedding_role.py
.venv/bin/python -m alembic upgrade head
.venv/bin/python scripts/check_embedding_database.py
# Initialize the model environment only if absent. Use the project uv version.
.cache/bin/uv venv --python .venv/bin/python .cache/p2.3b/runtime
.cache/bin/uv pip sync --only-binary :all: --require-hashes --python .cache/p2.3b/runtime/bin/python evals/p2_3b/feasibility/runtime.txt
.venv/bin/python scripts/provision_embedding_artifacts.py .cache/p2.3b/models/e5-small
.venv/bin/python -m evidoc.embeddings.worker --verify-model --python .cache/p2.3b/runtime/bin/python --model-dir .cache/p2.3b/models/e5-small
.venv/bin/python -m evidoc.embeddings.worker --python .cache/p2.3b/runtime/bin/python --model-dir .cache/p2.3b/models/e5-small --threads 8
```

Leave the last command in its own terminal. Inspect status through the authorized document panel. Use Ctrl+C in the worker's terminal or send SIGTERM to the specific worker PID you started. The supervisor stops accepting work, gives the current attempt a terminal interruption when it still owns the lease, and kills and reaps its child. An abrupt exit leaves a durable claim. A new instance can take over once the database lease expires. Duplicate supervisors for the same database exit 2. A named test database requires test configuration and the recorded fixture. A preflight without artifacts fails. Job-only processing can be exercised with the explicit one-shot option, which exits nonzero on an unavailable model or failed attempt.

The password file .secrets/embedding_worker_password must be owner-private. The runtime API uses its existing separate account. Container initialization alone does not establish the worker role. The offline role tool is required before migration 0008 and establishes no role chain that the worker can assume. The worker CLI uses loopback PostgreSQL. Keep its executable, native libraries, environment directory and artifact directory under trusted local administration.

## Claims, authorization and deletion

One queue row per lexical index and fixed semantic profile doubles as the publication record. New and explicit retry requests persist a scoped fingerprint. A new authorized Owner or Admin session may rebind an explicitly retried terminal attempt. Repeat the same intent key after an ambiguous response. Queued and running work is limited to 16 globally and 4 per workspace. At most 512 nonpurged job records are retained. FIFO among queued jobs and the per-workspace quota bound the amount of work that any workspace places ahead of another. The one running row and supervisor session advisory lock are separate guards. Worker logic obtains a fresh random lease token on each claim and stores only its digest. Lease decisions use PostgreSQL clock time. Leases last up to 35 seconds, are renewed between batches and are capped at 330 seconds per attempt. Attempts stop after three claims. An expired claim moves to the back of the queue or fails when its attempts are exhausted.

The worker LOGIN has no explicit table grants. Its fixed-path SECURITY DEFINER functions are owned by a separate NOLOGIN role with scoped source policies, narrow grants and no bypass privileges. Only the worker can claim, read a bounded page for a valid token, renew, signal, fail or publish. Only the API runtime can request a mutation in its current tenant context. Current role, session expiry and exact index, extraction, span, version and source generation are checked before releasing each source batch and before publication. The initiating session must still be live. A terminal authority failure can be retried explicitly with a new authorized session and intent. Existing runtime context is trusted application input within PostgreSQL. A compromised supervisor with the worker credential could claim eligible queued jobs as a worker. It cannot read arbitrary documents through the constrained functions or progress another attempt without its token. The supervisor is trusted local application code. It runs as the operator's OS user and can read files available to that OS user. The model child is the boundary that denies file and credential access before any document input.

Requests take the document lock before taking a job lock. Claim scans take the global queue capacity lock and a job lock, with no document lock. Source pages use a shared document guard and a short job lock. Final publication uses the exclusive document advisory lock and job row lock before the storage-capacity lock. Heartbeats use only a job lock. Cancellation commits a terminal state and invalidates the token under the document guard, so a later finish fails. A committed finish wins over any later cancellation. No transaction, row lock or original-storage flock is held through inference.

CR06 denies status and raw vector access at logical deletion. A guarded database trigger cancels queued and running jobs and clears their leases in that deletion transaction. Current source checks also fence late publication. The existing manual reconciler redacts vectors, represented text digests, ranges and claim/progress metadata before chunks and originals. Child memory can hold the current bounded batch until it finishes or the frame timeout kills the process. No vector payload is written to temporary files. Keep the 24-hour offline purge target and future backup-deletion journal. PostgreSQL old pages, WAL and backups are outside immediate physical deletion.

## Inference and publication limits

The child receives a clean environment and dedicated pipes. Artifact bytes are hash-verified immediately before load. Startup denies socket creation before native imports, loads only the pinned CPU model and then installs a TSYNC seccomp allowlist on the entire process. A ready signal requires active checks for file, network and fork denial. The child has no ambient file descriptors beyond its process streams. Parent death terminates the child. Frame size is capped at 1 MiB with a 25-second reply timeout. Parent processing uses a 300-second ceiling, model space is bounded to 3 GiB virtual memory, and an observed RSS above 2 GiB ends the attempt. A reusable child is recycled after one hour at a job boundary. There are at most eight canonical chunks per IPC request and at most eight encodings per native batch.

The fixed profile uses passage prefix, 512-token inputs with specials, attention-mask pooling and normalized float32 vectors of 384 dimensions. Tokenizer offsets supply tentative split points. Each exact substring is re-encoded and must fit. All code points of each lexical chunk are covered with consecutive nonoverlapping intervals within that chunk. Chunks of the current [index profile](indexing.md#passages) do not overlap. The 16-subwindow cap per lexical chunk is an explicit fail-closed limit, not proof of coverage for every input. The cap permits significant headroom over the tested English, French, dense ASCII and difficult Unicode inputs while limiting IPC amplification to 128 subwindows. An out-of-bound source fails with no publication. At most 6144 vectors for at most 2100 chunks stage in parent memory and 64 MiB logical vector accounting is allowed globally. Each row accounts for 1728 bytes including a 192-byte allowance over the raw float coordinates. Physical PostgreSQL size is measured independently.

One bounded SQL publication call checks token, lease, cancellation, authority, complete chunk coverage, ordinal sequence, exact substring hashes, vector dimensions, norm and storage capacity. Complete vectors and terminal success commit together. Success uniqueness does not imply exactly-once model execution. Online vector search is a separate milestone.

## Local acceptance and CI

Use the recorded disposable PostgreSQL fixture. Run the queue and pinned-model gates sequentially and before preparing browser identities. The model gate requires the isolated environment and both pinned files. Missing artifacts or skipped cases fail it. CI explicitly provisions them before the model gate and the existing installed-Chrome runner. Local benchmark commands produce sanitized metrics from the actual API, worker and database.

```bash
.venv/bin/python scripts/auth_test_database.py create
.venv/bin/python scripts/check_embedding_integration.py queue
.venv/bin/python scripts/check_embedding_integration.py model
.venv/bin/python scripts/measure_embedding_worker.py --threads 8 --output .cache/p2.3b.1/benchmark.json
.venv/bin/python scripts/measure_embedding_worker.py --threads 12 --calibration --output .cache/p2.3b.1/calibration.json
.venv/bin/python scripts/prepare_browser_identity.py
.venv/bin/python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
.venv/bin/python scripts/cleanup_document_browser.py
.venv/bin/python scripts/auth_test_database.py drop
```

The query benchmark uses hardcoded fictional text routed through the same model process after a real document batch. It measures arrival-to-next-boundary delay without adding a query endpoint. The released application has no runtime dependency on that benchmark. Python 3.13.9 and Expat 2.6.3 patch review remains a public deployment blocker.

## Interactive query inference

Run `.venv/bin/python scripts/init_local.py` once to initialize the ignored owner-private query capability file. Restart only your existing local Citelith worker if it was already running. The worker binds the per-database socket in its owner-private directory after obtaining the PostgreSQL single-supervisor lock. Both processes verify Linux peer credentials. The worker additionally verifies the local capability, validates the operation and query, and accepts one bounded packet per dedicated connection. A random request ID, monotonic deadline, write/read bounds and peer-close checks bind the response to the request. Local processes with the application's Unix identity and access to its credentials are within the trust boundary. The socket cannot expose source payloads or invoke job operations.

The API checks the live Actor and membership in a short database transaction before local inference. It closes that transaction before forwarding. It opens a fresh authorized transaction for ranking and delivery. Request cancellation or timeout closes the local connection. The model controller discards an interrupted reply by closing its private child pipes and recycling the child before further encoding. Query text and resulting vectors never enter persistent storage. Existing log events carry status and coarse timing without text.

A single process services one query after each document batch and after the lease heartbeat. An idle worker wakes on socket readiness. The document queue is examined between idle requests, and a full transport backlog cannot build an unbounded in-memory queue. The same native child applies the E5 query prefix, 512-token cap, masked mean pooling, finite 384-dimensional validation and L2 normalization. Longer token sequences fail explicitly. The child still receives only inherited pipes under the existing seccomp profile and runs without database credentials. Document deadlines remain 300 seconds per process attempt and 330 seconds from the database claim. The test-only batch calibration switches between four and eight chunks without changing production inference parallelism or lease limits.

See [search states and coverage](retrieval.md) and the [source review and plan](decisions/P2.3b.2-retrieval-plan.md).
