# Local setup and verification

## Verified binary writer

Tested on Ubuntu 26.04.1 amd64 with GCC 15.2, GNU make, curl, dpkg, tar,
xz, standard CPython build headers (including SSL, zlib and compression
libraries), libseccomp, libffi8 3.5.2-4 and both libexpat1 and libexpat1-dev
2.7.4-1ubuntu0.5. The writer requires Linux procfs and the reviewed Ubuntu
library. A standalone interpreter with the same Python version can bundle
another Expat. The version file alone cannot select the correct build.

From the repository root in a fresh Bash shell, select the private paths.
Repeat this block in every shell, including the API shell.

```bash
unset PYTHONHOME PYTHONPATH
export PATH="$PWD/.cache/bin:$PATH"
export R="$HOME/.local/share/evidoc/p51e"
export UV_PROJECT_ENVIRONMENT="$R/venv" UV_PYTHON="$R/python/bin/python3.13"
export UV_PYTHON_DOWNLOADS=never
```

For first installation only, provide uv 0.13.8 and fresh private paths.
The build checks pinned SHA-256 values for the official Python tarball and
Ubuntu libffi headers. It extracts headers temporarily and uses the system
Expat. No sudo or global install is needed. Stop on any error.

```bash
bash scripts/build_parser_python.sh &&
test ! -e "$UV_PROJECT_ENVIRONMENT" &&
uv sync --locked --python "$UV_PYTHON" --no-python-downloads
```

For every activation, after selecting the paths above, run

```bash
source "$UV_PROJECT_ENVIRONMENT/bin/activate" &&
"$UV_PROJECT_ENVIRONMENT/bin/python" -IB scripts/check_parser_runtime.py
```

Require a successful check before starting a writer. Keep the exports for
all uv commands and use the activated Python for the commands below.
Avoid unqualified uv installs, automatic Python downloads and the retained
baseline `.venv`. The frozen Playwright launchers still hard-code that path.
For binary verification use temporary launcher copies that select the
private interpreter for the backend and helpers, keeping Chrome sandboxed.

Drain all writers and wait for in-flight extractions before changing the
checkout, runtime or schema. Require `0011_binary_profiles` and the
[compatible reader](binary-sources.md#binary-profile-compatibility-0011_binary_profiles).
Keep the previous checkout revision and environment recoverable. An editable
environment follows source edits, so changing environments alone cannot
restore previous code. After current provenance exists, keep 0011 and
disable binary submissions during recovery. Restore the verified runtime
and repeat the checker before resuming. Never downgrade populated data.
Public hosting still requires independent acceptance, security and isolation
review on the target host, operational backup and purge validation, and
separate deployment authorization.

## Current retrieval checkpoint

V1 [evidence discovery](retrieval.md#evidence-discovery) uses the same restricted roles and E5 worker. For an existing 0008 installation follow [the operator procedure](#advancing-a-local-main-database-from-0008).

The current API expects Alembic `0011_binary_profiles`. Read [setup and reproduction](#p23b2-local-passage-retrieval) before starting the worker and API.

## P2.3b.1 worker

Provision the restricted database role and apply migrations through the current head. Embedding processing uses the separately started local worker. Follow the [worker and model guide](embedding-worker.md) for exact commands, pinned artifacts, cancellation, cleanup and CI prerequisites. The lexical workflow works without a running model.

## P2.3a local lexical baseline

P2.2b was approved locally. P2.3a adds exact deterministic chunks and bounded workspace-native lexical search. Read the [indexing contract](indexing.md), [report](reports/P2.3a-chunking-lexical-report.md) and [evaluation reproduction](../evals/p2_3a/README.md). Existing [binary isolation](binary-sources.md), [TXT/Markdown provenance](extraction.md) and [private originals](documents.md) remain unchanged. Use the verified local writer above. Public deployment remains blocked.

## Current verification status

P1.1 is approved by the user's 2026-11-30 authorization. Its local verification passed PostgreSQL 18.7, pgvector 0.8.7, Alembic, all nine real database tests and direct/proxy readiness HTTP 200. An isolated marker survived the user's normal container restart; changed PostgreSQL start time and runtime recovery were independently verified. Database tests need no Docker access when PostgreSQL is already running. Sandbox TCP restrictions may require sanctioned host execution. See [P1.1 verification evidence](reports/P1.1-final-verification-report.md); its awaiting-review status is historical.

## Environment

Recommended Windows environment: WSL2 Ubuntu, VS Code Remote WSL, checkout in the Linux filesystem (for example `~/src/evidoc`), Docker Desktop WSL integration. All project commands below run in Bash inside WSL/Linux, from repository root unless stated otherwise. Windows setup of WSL/Docker Desktop itself is outside these commands. Do not start a second Docker daemon inside WSL when using Docker Desktop.

Required: private CPython 3.13.18, uv >=0.13.8,<1, Node 24.16.0 (see `.nvmrc`), npm, Git, Docker Engine and Compose v2+. Confirm version availability/security patches before installing; Lexical works without a model. Evidence discovery needs the pinned CPU E5 runtime and weights. The assessed environment was native Ubuntu 24.04 with only Python 3.12.3 initially available, default Node 22.16.0 and an additional Node 24.16.0 installation. It was not WSL. Initial uv 0.9.13 had a stale Python download catalogue; uv 0.13.8 was subsequently installed in the ignored project tool cache. Use the explicit interpreter selection above.

## First setup and dependency resolution

In this existing workspace, the current uv was installed under ignored `.cache/bin`; select it with `export PATH="$PWD/.cache/bin:$PATH"` before uv commands. A fresh checkout must provide uv >=0.13.8 separately; the cache is deliberately not committed. The initial system uv 0.9.13 does not satisfy the project requirement.

```bash
python3 scripts/init_local.py
python3 scripts/init_auth_local.py
# If nvm is installed:
nvm install
nvm use
# Complete the verified binary writer setup above before running the backend.
npm --prefix frontend ci --ignore-scripts
```

`init_local.py` creates `.env` and `.secrets/` with generated local credentials and owner-only permissions. `init_auth_local.py` creates only the additional identity credential and absent public loopback auth settings; neither creates an application user. It does not print/overwrite them. Never paste these files or `docker inspect` environment output into reports. `.env.example` is a placeholder template and must fail configuration validation until populated. Keep the root working directory when starting the backend/migrator because local paths are root-relative. Do not export migration/admin passwords into the application environment.

Manifest ranges describe compatible families; reviewed lockfiles select exact transitive versions. If upstream resolution finds incompatible APIs or unavailable releases, report and correct the manifest with evidence; do not remove checks to force a lock. `uv sync --locked` and `npm ci` are the clean-install path, not unlocked installs during ordinary development. CI uses `--ignore-scripts` for npm; the selected Vite native package/build worked with this mode during actual frontend validation.

## Database initialization

```bash
docker pull pgvector/pgvector:0.8.7-pg18-bookworm
docker image inspect pgvector/pgvector:0.8.7-pg18-bookworm --format '{{index .RepoDigests 0}}'
# Compare the resolved digest with the already pinned compose.yaml reference.
# Any deliberate image update requires a reviewed digest change and DB revalidation.
docker compose config --quiet
docker compose up -d --wait
docker compose ps
uv run --no-sync python scripts/provision_identity_role.py
uv run --no-sync python scripts/provision_tenant_role.py
uv run --no-sync python scripts/provision_document_role.py
uv run --no-sync python scripts/provision_embedding_role.py
uv run --no-sync alembic upgrade head
uv run --no-sync alembic current
uv run --no-sync python scripts/check_database.py
uv run --no-sync python scripts/check_auth_database.py
uv run --no-sync python scripts/check_tenant_database.py
uv run --no-sync python scripts/check_document_database.py
uv run --no-sync python scripts/check_extraction_database.py
```

Postgres publishes only to `127.0.0.1:55432`; local applications use that address. Database name is `evidoc`. The PostgreSQL 18 volume mounts the parent `/var/lib/postgresql` path. Container initialization creates the original owner/migrator/runtime roles, schemas and vector extension. The explicit offline provisioner adds restricted identity/NOLOGIN helper roles using the existing private bootstrap credential. Alembic applies `0001_foundation` through `0011_binary_profiles`, creating reviewed identity, workspace/membership and document entities/helpers. P2.1 adds the offline restricted NOLOGIN cleanup role, without a new runtime credential. Initialization is one-time on an empty volume: restarting does not rotate passwords or rerun SQL. Do not delete a volume to repair a credential mismatch. Keep original credentials, or perform a separately reviewed rotation with the database administrator.

The official container entrypoint starts with root bootstrap and drops to postgres. Our small wrapper reads owner-only role-secret files before that drop, since local Compose bind-backed secrets do not portably remap ownership. The sourced init script clears those transient variables after role provisioning. The running database now has the expected roles, schemas and extension; Codex verified them over TCP after user-operated startup. Do not set executable mode on `infra/postgres/init.sh`; it must remain sourced by the official entrypoint. Do not enable shell tracing or SQL statement logging during secret provisioning.

`evidoc_owner` is NOLOGIN and owns the database/application schema. `evidoc_migrator` is NOINHERIT and explicitly switches to owner only in the migration command. `evidoc_runtime` has CONNECT, schema USAGE and SELECT on Alembic metadata, with no ownership, CREATE, TEMP, TRUNCATE, superuser/BYPASSRLS or privileged role membership. The backend accepts only this runtime username. P1.2a adds a separate restricted `evidoc_identity` role with identity-table CRUD and a NOLOGIN `evidoc_session_fn` role with minimal column SELECT; the business runtime receives only EXECUTE on the validity helper. Neither login owns the database/schema or can assume privileged roles. P1.3a adds forced-RLS workspaces/memberships and a NOLOGIN policy helper with selected-column reads only. Runtime creation uses column INSERT grants and scoped policies, never a privileged write connection. P2.1 additionally protects documents/versions/operations with forced RLS and composite tenant-parent FKs; scoped deletion and offline reconciliation follow the document guide. P2.2a adds forced-RLS extraction runs/compact source spans and extends offline redaction; future worker/chunk/citation tables require later authorization. This bootstrap is local-only and does not prove tenant isolation.

## Start the application

Terminal 1, repository root:

```bash
uv run --no-sync uvicorn evidoc.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Terminal 2, repository root:

```bash
npm --prefix frontend run dev
```

Open `http://127.0.0.1:5173`. The Vite proxy forwards same-origin `/api` to port 8000. Backend base is `/api/v1`; liveness `/api/v1/health/live`, readiness `/api/v1/health/ready`, OpenAPI UI `/api/docs`. Readiness requires the restricted business runtime, expected Alembic `0011_binary_profiles` revision and functioning restricted identity connection, not merely a responding process. Liveness stays available when Postgres fails. Nothing here claims production serving: `vite preview` does not provide the development API proxy; a deployment reverse proxy is later scope.

Use `--no-access-log`: Evidoc emits allowlisted structured request IDs/status/timing without URLs, query strings, credentials or exception bodies. Do not turn on SQL echo or copy raw configuration into issue reports. Browser service states distinguish loading, dependency-unready, disconnected and unexpected response; P1.2b adds login/restored session/logout and explicit uncertain-result recovery. For an intentional development identity and isolated real-browser checks, follow the frontend/browser guide above. The selected-workspace UI retains originals and adds intentional extraction/line preview. Browser fixtures and five fresh-server suites (auth/workspaces/documents/extraction/binary) use real PostgreSQL and isolated private storage; details are in the extraction guide. No member administration or RAG.

## Checks

For a disposable rehearsal with **no application database connection**, use
the activated interpreter and a fresh fixture state. The stock create/drop
helper connects to `evidoc` for database administration. Use this temporary
copy for both operations instead. It changes only the administrative
connection to `postgres` and retains the name, state and ownership guards.
Run from the repository root with no database overrides. Stop on any failure.

```bash
fixture_tool=$(mktemp) &&
sed 's/with connect("evidoc", autocommit=True)/with connect("postgres", autocommit=True)/' \
  scripts/auth_test_database.py > "$fixture_tool" &&
grep -q 'with connect("postgres", autocommit=True)' "$fixture_tool" &&
python "$fixture_tool" create
```

The helper's subprocess settings expire when it returns. The standalone
catalog checks otherwise use the configured application database. For
fixture checks, run this subshell after creation.

```bash
(
  set -e
  db=$(python -c 'import json; print(json.load(open(".cache/p1.2a/test-database.json"))["database"])')
  [[ $db =~ ^evidoc_test_[0-9a-f]{12}$ ]] || exit 1
  export EVIDOC_ENVIRONMENT=test EVIDOC_DB_NAME="$db"
  python -m alembic current
  python scripts/check_index_database.py
  python scripts/check_embedding_database.py
)
```

Expect `0011_binary_profiles (head)` and both checks passing. After stopping
fixture services, run `python scripts/cleanup_document_browser.py` if browser
storage was created, then `python "$fixture_tool" drop && rm -- "$fixture_tool"`
in the original shell. The broader suite below is separate and includes
configured-database checks.

```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest -m 'not integration'
# Exclusively create/migrate an isolated auth test database; refuses pending state:
uv run --no-sync python scripts/auth_test_database.py create
EVIDOC_FOUNDATION_USE_FIXTURE=1 EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 EVIDOC_RUN_TENANT_TESTS=1 EVIDOC_RUN_DOCUMENT_TESTS=1 EVIDOC_RUN_EXTRACTION_TESTS=1 EVIDOC_RUN_BINARY_TESTS=1 EVIDOC_RUN_INDEX_TESTS=1 EVIDOC_RUN_EMBEDDING_TESTS=1 EVIDOC_RUN_REAL_MODEL=1 uv run --no-sync pytest
uv run --no-sync python scripts/check_auth_integration.py
uv run --no-sync python scripts/check_tenant_integration.py
uv run --no-sync python scripts/check_document_integration.py
uv run --no-sync python scripts/check_extraction_integration.py
uv run --no-sync python scripts/check_binary_integration.py
uv run --no-sync python scripts/check_index_integration.py
uv run --no-sync python scripts/check_embedding_integration.py queue
uv run --no-sync python scripts/check_embedding_integration.py model
uv run --no-sync python scripts/check_embedding_integration.py retrieval
uv run --no-sync python scripts/check_embedding_integration.py retrieval-model
uv run --no-sync python scripts/check_embedding_database.py
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/check_database.py
uv run --no-sync python scripts/check_index_database.py
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python3 scripts/check_connectivity.py
python3 scripts/check_docs.py
python3 scripts/check_secrets.py
```

Without opt-in flags pytest skips integration suites. The unit-only selector deliberately deselects them. Use the complete opt-in command and the seven historical plus the two worker and two retrieval gates for local acceptance. Each real test failure stops acceptance, including missing PostgreSQL or an invalid recorded fixture. The checks use genuine PostgreSQL and private test storage. Frontend unit/component tests use synthetic HTTP responses. The Chrome runner uses actual servers, and the local gates are separate from remote GitHub Actions. Continue to the browser workflow below before removing the recorded fixture. The historical P1.1 persistence probe is separate from P2.3a verification; do not run the optional restart probe for this milestone.

### Persistence when Docker requires user-operated sudo

Keep the same root working directory, configuration and ignored `.cache/` state throughout both phases. Prepare over TCP, without Docker access:

```bash
python scripts/check_recovery.py --prepare
```

The helper commits a marker in a unique probe schema, saves the server start time and writes private state under `.cache/p11-persistence-probe.json`. It refuses to overwrite a pending probe. The user then runs this **single command** in an ordinary terminal:

```bash
sudo docker restart evidoc-postgres-1
```

After PostgreSQL accepts connections again, verify over TCP:

```bash
python scripts/check_recovery.py --verify
```

Expected: `PASS: PostgreSQL restart observed; marker persisted; runtime readiness recovered`. Successful verification removes only its probe table/schema and saved state. An unchanged server start time fails verification; failed manual verification keeps state for retry. Do not delete the volume or use a database reset. Five unit cases reject unsafe/invalid saved probe identifiers; actual persistence is proved separately against PostgreSQL. Without phase flags, the existing CI mode restarts through unprivileged Docker and cleans its own probe automatically; Codex does not run that mode where Docker requires sudo.

## Stop, restart and diagnose

Stop API/frontend with Ctrl+C. Keep database contents:

```bash
docker compose stop
docker compose start
docker compose up -d --wait
# Or remove containers/network while keeping the named volume:
docker compose down
```

Do not use `down -v`, prune volumes or remove existing data without explicit authorization. A database outage should show service-not-ready; after restart, click Check again. A stopped backend may produce a proxy error and show connection-check-failed; a browser network failure shows unable-to-connect. Neither state claims readiness.

- Docker socket denied: this native-Ubuntu host uses user-operated sudo for Docker administration. If PostgreSQL is already running, connect to 127.0.0.1:55432 directly; tests/migrations/readiness do not require Docker daemon access. Use the two-phase persistence workflow above when a restart needs user action. Do not change socket permissions/groups automatically. Sandbox TCP EPERM is a separate execution restriction; use sanctioned host execution or an ordinary user terminal. WSL/Desktop integration is not relevant to this host.
- Registry DNS/offline: restore network/DNS through the environment administrator. Existing caches did not contain the approved dependency set. Do not downgrade architecture silently to fit a cache.
- Python missing: follow the verified build above. Stop if any prerequisite or checksum differs.
- Port conflict: check local ports 55432/8000/5173; Vite uses strictPort to prevent an unnoticed proxy mismatch. Coordinate port changes across Compose/settings/proxy.
- Readiness 503: verify Compose health, secrets match the persistent volume, offline identity provisioning and migrations completed, and both restricted-role grants exist. Health intentionally omits diagnostic details/secrets; inspect only safe local status.
- Protected `.git`: the sandbox shows a synthetic read-only placeholder. Sanctioned host execution sees the actual writable checkout and permits normal local Git initialization/checkpointing. Do not delete/replace the sandbox mount, redirect metadata or change ownership. If the approved host path is unavailable, use an ordinary user terminal for the local checkpoint; do not create a remote or push.

## Private document storage and manual recovery

Defaults are documented in .env.example: `.storage/documents`, private0700/0600,2 MiB per supported TXT/Markdown/PDF/DOCX original,64MiB aggregate original/staging budget. Existing .env files need no rewrite; settings supply defaults. Never place storage in frontend/public or change permissions to bypass refusal. Storage is database-bound; browser fixtures use a separate ignored root. No file bytes/names/credentials in browser storage, URL or logs.

After a crash or logical deletion, use the bounded offline workflow in [documents](documents.md#cross-resource-consistency-and-recovery): `python scripts/reconcile_documents.py --limit 100`, repeat with its opaque next_cursor when needed. Existing private migrator assumes only the restricted cleanup role; API never loads that credential. Exit1 means a fault/missing blob/observed overdue obligation requiring investigation. Do not delete directories/volumes to repair it. Physical purge target24h requires the local operator; no scheduler, production deadline or backed-up restore guarantee exists. Immediate tombstone denial remains active throughout.

Real PostgreSQL, Chrome, loopback servers, Starlette TestClient and Git metadata changes may require sanctioned host execution because the Codex sandbox can restrict sockets/event-loop wakeups or Git writes. Use the exact same commands in an ordinary terminal if that execution path is unavailable; do not weaken a test or policy. Remote GitHub Actions and human accessibility/TLS/restore verification remain separately reported NOT RUN.


## Extraction verification and maintenance

Use the existing restricted document roles, pinned parser dependency and host libseccomp. First run the parser probes, fixture migration and all 21 real binary cases. After success, apply `uv run --no-sync alembic upgrade head` to the main database and audit it. Never reset/seed main data. Keep `auth_test_database.py` private state until all regression/gate/browser checks and guarded cleanup finish; shared fixtures must be tested sequentially, not in concurrent pytest processes.

Dedicated gates require foundation 9, auth 60, tenant 65, documents 80, text extraction 54 and binary 21 real cases, with zero skipped. The two extraction gates compare the complete reviewed classname/name manifest and rejects equal-count substitutions. The local full suite requires all six flags shown above. Unit-only runs intentionally exclude integration and are not database evidence. CI calls all gates, the extraction catalog audit and the five actual Chrome suites; remote GitHub Actions execution is separately NOT RUN.

After backend gates, prepare only the recorded browser identities and run installed system Chrome (no download):

```bash
uv run --no-sync python scripts/prepare_browser_identity.py
uv run --no-sync python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
uv run --no-sync python scripts/cleanup_document_browser.py
uv run --no-sync python scripts/auth_test_database.py drop
```

Browser fixtures bind only loopback ports 15173 (Vite) and 18000 (API), leaving the normal development ports available. Browser storage intentionally remains `.cache/p2.1/browser-storage` so the original document security journeys retain their exact private-file probes. Reports for all five suites are under ignored `.cache/p2.2b`; they contain fictional fixture data and are not published. The committed validation JSON is sanitized and machine-derived.

The existing offline `uv run --no-sync python scripts/reconcile_documents.py --limit 100` now also returns `extractions_recovered/extractions_purged` counts, redacts deleted derived text before original purge and fails stale running attempts after60s. Existing migrator assumes only the non-owner cleanup role; no runtime maintenance credential. Continue with `--after <next_cursor>` as needed. The24h target still requires operator action. The same offline command redacts PDF/DOCX locators. Scheduler, chunk, embedding, citation, history and backup deletion remain future work. Bounds and source-health limitations are in [extraction](extraction.md).


## PDF/DOCX parser prerequisite and gate

Local binary parsing requires Linux with kernel seccomp filters and the installed system library `libseccomp.so.2` (Ubuntu package `libseccomp2`). Use the existing locked environment. The parser library pin is in `uv.lock`. There is no Docker operation for parser verification. On an unsupported or restricted host the filter fails closed and binary processing returns a safe service failure.

```bash
uv run --no-sync pytest backend/tests/test_parser_isolation.py backend/tests/test_binary_parser.py
# Use the guarded disposable DB prepared above.
uv run --no-sync python scripts/check_binary_integration.py
uv run --no-sync python scripts/check_index_integration.py
```

The binary gate requires every exact reviewed case identity with no substitutions or skips. Run the original five gates as well. Migration0006 must pass on the disposable DB before main upgrade. The physical reconciliation command also redacts PDF/DOCX format locators. The 24-hour target remains manual.

## Lexical evaluation and maintenance

Before applying0007 to existing main data, create only the recorded disposable fixture, run the66-case `scripts/check_index_integration.py` gate and its migration round trip. Then `uv run --no-sync alembic upgrade head` is additive; never reset/seed main. Run the seven gates sequentially because fixture test identities/storage are shared. `scripts/check_index_database.py` is a read-only actual runtime/owner/helper/RLS/generated-vector/GIN audit. Tests require a real already-running PostgreSQL; Docker access is unnecessary.

For repeatable evaluation, follow [frozen corpus instructions](../evals/p2_3a/README.md). A subsequent evaluation is a regression rerun of exposed held-out data, not a fresh unseen test. Do not overwrite first-run results or select parameters using held-out scores. Comparison uses PostgreSQL temporary tables; selected evaluation uses the actual upload/extract/index/search flow exclusively in the recorded fixture.

The browser runner preserves the20 approved journeys and adds3 real lexical journeys (23 total) on private15173/18000 ports. Do not stop user-owned8000/5173 servers. It resets only recorded fixture identities/workspaces, uses installed Chrome, and rejects skipped/flaky/failed/missing counts. Prepare browser identities **after** pytest/gates, which replace fixture actors. Do not run fixture suites concurrently.

Existing offline `scripts/reconcile_documents.py --limit 100` additionally reports indexes_recovered/indexes_purged and redacts chunks/lexemes before extraction payload/original purge. It must be run intentionally by the operator, not by the API or a scheduler. No immediate WAL/backup/media erasure is claimed. Keep fixture credentials private through source/staged secret scans, then use the guarded browser-storage cleanup/database drop commands above. Do not remove unrelated main originals or volumes.

Manual browser check: sign in, select/create a workspace, upload a fictional supported file, explicitly extract and index it, search for an actual term, inspect source coordinates/preview, delete it and verify empty results. Verify a Member can search but cannot index, a foreign identity gets no content, and switching workspace/signing out conceals prior results. Queries/content must stay out of URL and browser storage. No chatbot or generated answers are present.

### P2.3b.2 local passage retrieval

Initialize the local query capability with `python scripts/init_local.py`. Existing credentials are reused. On the recorded disposable database, migrate through Alembic head and run the restricted catalog and PostgreSQL gates before selecting a rollout. The application expects `0011_binary_profiles`. Apply the ordinary `alembic upgrade head` command to your configured local application database when you are ready to run this checkpoint. Back up local application data following your existing procedure. Revision 0011 also expands the binary allowlist and enforces one live publication per version. They preserve original and derived data.

Use the [local worker guide](embedding-worker.md) and [search modes and errors](retrieval.md). In the browser, index two fictional documents and publish embeddings for one. Search with each explicit mode and inspect the actual source. Confirm the coverage shows one of two, and that stopping the owned worker leaves lexical search available. Delete an indexed source from the application and confirm search conceals its results.

The recorded database must be the only target of fixture code. With the pinned offline model present, reproduce the lexical, scheduling and comparative reports in a fresh output location. Run these commands sequentially because the suites share the fixture.

```bash
python scripts/auth_test_database.py create
python scripts/measure_lexical_recovery.py --output .cache/lexical-recovery --equivalence
python scripts/evaluate_lexical.py --compare-baseline --output .cache/lexical-regression.json
python scripts/measure_retrieval_contention.py --output .cache/retrieval-contention
python scripts/evaluate_retrieval.py historical --output .cache/historical-retrieval.json
python scripts/evaluate_retrieval.py development --output .cache/development-retrieval.json
python scripts/check_embedding_integration.py retrieval
python scripts/check_embedding_integration.py retrieval-model
python scripts/auth_test_database.py drop
```

The authorized v2 held-out comparison used the [approved annotations](../evals/p2_3b_2/comparative/annotation-review-v2.md) and the fixed `held-out-v2` evaluator. See the [final report](reports/P2.3b.2-final-evaluation-report.md) for exact commands and the first-run result. A repeat uses exposed data. GitHub Actions execution is a separate check from the local commands above.

### Advancing a local main database from 0008

Only after owner approval, confirm that the disposable migration and restricted-role checks passed. In a maintenance window block new writes, drain in-flight requests and stop your API, worker and offline writers. Confirm with other operators that all writers are idle. While writes remain stopped, pair a restorable database backup with the matching private originals and storage metadata from the same window. Record the revision, checkout and runtime with that pair. Verify restoration separately in isolation. Retain all role credentials, the PostgreSQL volume, previous checkout and `.venv`. Use the verified writer activation above from the repository root without test overrides.

```bash
python -c 'import sys; from evidoc.core.config import Settings; s=Settings(); s.environment=="local" and s.db_name=="evidoc" and s.db_host in ("localhost","127.0.0.1") and s.db_port==55432 or sys.exit("Wrong target"); print("Local application target confirmed")' &&
python -m alembic current &&
python -m alembic heads
```

Stop on any mismatch. Expect current `0008_embedding_worker` and only head `0011_binary_profiles`. The following owner-operated step applies the retrieval read policies and binary compatibility migration after separate approval for all three. P3.1-E adds no migrations. Stop on any failure.

```bash
python scripts/init_local.py &&
python -m alembic upgrade 0011_binary_profiles &&
python -m alembic current &&
python scripts/check_index_database.py &&
python scripts/check_embedding_database.py
```

Expect `0011_binary_profiles (head)` and both checks passing. With the existing pinned artifacts, verify the model and leave the worker running in a separate terminal.

```bash
python -m evidoc.embeddings.worker --verify-model --python .cache/p2.3b/runtime/bin/python --model-dir .cache/p2.3b/models/e5-small &&
python -m evidoc.embeddings.worker --python .cache/p2.3b/runtime/bin/python --model-dir .cache/p2.3b/models/e5-small --threads 8
```

[Start the API and frontend](#start-the-application). Require HTTP 200 from
`/api/v1/health/ready` on both `http://127.0.0.1:8000` and
`http://127.0.0.1:5173`. On failure keep submissions paused. Recheck the
target, current revision, runtime checker and role checks, then check API
and proxy connectivity. Restart only the affected services and repeat both
probes. Verify worker health separately with a fictional
[discovery and comparison](retrieval.md#evidence-discovery) with completed
embeddings before reopening writes. No generator or verifier process is needed.
If recovery requires restoration, isolate the failed state and restore the
verified pair together under a separately approved recovery procedure.
Never downgrade populated data or mix restored rows with newer originals.


The [P3.1 offline generation probe](generation-feasibility.md) is an explicit developer command for fictional data. The standalone retrieval setup above is sufficient for normal local application use.
