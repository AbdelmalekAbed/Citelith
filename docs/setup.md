# Local setup and verification

## P2.2a local application baseline

P2.1 is approved locally; P2.2a adds explicit deterministic TXT/Markdown extraction and bounded inert source preview. See [extraction/provenance](extraction.md), [P2.2a report](reports/P2.2a-text-extraction-report.md), [original storage/recovery](documents.md) and [tenant contract](tenant-isolation.md). Preserve the approved270 backend/70 frontend/14 Chrome baseline. No PDF/DOCX/OCR, workers, chunks, embeddings, retrieval, inference/RAG or deployment is authorized.

## Current verification status

P1.1 is approved by the user's 2026-11-30 authorization. Its local verification passed PostgreSQL 18.7, pgvector 0.8.7, Alembic, all nine real database tests and direct/proxy readiness HTTP 200. An isolated marker survived the user's normal container restart; changed PostgreSQL start time and runtime recovery were independently verified. Database tests need no Docker access when PostgreSQL is already running. Sandbox TCP restrictions may require sanctioned host execution. See [P1.1 verification evidence](reports/P1.1-final-verification-report.md); its awaiting-review status is historical.

## Environment

Recommended Windows environment: WSL2 Ubuntu, VS Code Remote WSL, checkout in the Linux filesystem (for example `~/src/evidoc`), Docker Desktop WSL integration. All project commands below run in Bash inside WSL/Linux, from repository root unless stated otherwise. Windows setup of WSL/Docker Desktop itself is outside these commands. Do not start a second Docker daemon inside WSL when using Docker Desktop.

Required: Python 3.13, uv >=0.13.8,<1, Node 24.16.0 (see `.nvmrc`), npm, Git, Docker Engine and Compose v2+. Confirm version availability/security patches before installing; no ML model/GPU is required. The assessed environment was native Ubuntu 24.04 with only Python 3.12.3 initially available, default Node 22.16.0 and an additional Node 24.16.0 installation. It was not WSL. Initial uv 0.9.13 had a stale Python download catalogue; uv 0.13.8 was subsequently installed in the ignored project tool cache. Use an updated uv and refresh the Python patch rather than assuming an old install is current.

## First setup and dependency resolution

In this existing workspace, the current uv was installed under ignored `.cache/bin`; select it with `export PATH="$PWD/.cache/bin:$PATH"` before uv commands. A fresh checkout must provide uv >=0.13.8 separately; the cache is deliberately not committed. The initial system uv 0.9.13 does not satisfy the project requirement.

```bash
python3 scripts/init_local.py
python3 scripts/init_auth_local.py
# If nvm is installed:
nvm install
nvm use
uv python install 3.13 --upgrade
# Install the reviewed locks; dependency updates require separate review:
uv sync --locked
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
uv run --no-sync alembic upgrade head
uv run --no-sync alembic current
uv run --no-sync python scripts/check_database.py
uv run --no-sync python scripts/check_auth_database.py
uv run --no-sync python scripts/check_tenant_database.py
uv run --no-sync python scripts/check_document_database.py
uv run --no-sync python scripts/check_extraction_database.py
```

Postgres publishes only to `127.0.0.1:55432`; local applications use that address. Database name is `evidoc`. The PostgreSQL 18 volume mounts the parent `/var/lib/postgresql` path. Container initialization creates the original owner/migrator/runtime roles, schemas and vector extension. The explicit offline provisioner adds restricted identity/NOLOGIN helper roles using the existing private bootstrap credential. Alembic applies0001_foundation through0005_extraction, creating reviewed identity, workspace/membership and document entities/helpers. P2.1 adds the offline restricted NOLOGIN cleanup role, without a new runtime credential. Initialization is one-time on an empty volume: restarting does not rotate passwords or rerun SQL. Do not delete a volume to repair a credential mismatch. Keep original credentials, or perform a separately reviewed rotation with the database administrator.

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

Open `http://127.0.0.1:5173`. The Vite proxy forwards same-origin `/api` to port 8000. Backend base is `/api/v1`; liveness `/api/v1/health/live`, readiness `/api/v1/health/ready`, OpenAPI UI `/api/docs`. Readiness requires the restricted business runtime, expected Alembic0005_extraction revision and functioning restricted identity connection, not merely a responding process. Liveness stays available when Postgres fails. Nothing here claims production serving: `vite preview` does not provide the development API proxy; a deployment reverse proxy is later scope.

Use `--no-access-log`: Evidoc emits allowlisted structured request IDs/status/timing without URLs, query strings, credentials or exception bodies. Do not turn on SQL echo or copy raw configuration into issue reports. Browser service states distinguish loading, dependency-unready, disconnected and unexpected response; P1.2b adds login/restored session/logout and explicit uncertain-result recovery. For an intentional development identity and isolated real-browser checks, follow the frontend/browser guide above. The selected-workspace UI retains originals and adds intentional extraction/line preview. Browser fixtures and four fresh-server suites (auth/workspaces/documents/extraction) use real PostgreSQL and isolated private storage; details are in the extraction guide. No member administration or RAG.

## Checks

```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest -m 'not integration'
# Exclusively create/migrate an isolated auth test database; refuses pending state:
uv run --no-sync python scripts/auth_test_database.py create
EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 EVIDOC_RUN_TENANT_TESTS=1 EVIDOC_RUN_DOCUMENT_TESTS=1 EVIDOC_RUN_EXTRACTION_TESTS=1 uv run --no-sync pytest
uv run --no-sync python scripts/check_auth_integration.py
uv run --no-sync python scripts/check_tenant_integration.py
uv run --no-sync python scripts/check_document_integration.py
uv run --no-sync python scripts/check_extraction_integration.py
# After browser checks, remove only its guarded blobs, then the recorded DB:
uv run --no-sync python scripts/cleanup_document_browser.py
uv run --no-sync python scripts/auth_test_database.py drop
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/check_database.py
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python3 scripts/check_connectivity.py
# Optional baseline restart probe: run only with explicit restart authorization and Docker access.
# Existing P1.1 persistence evidence is not rerun by ordinary P2.2a checks.
# uv run --no-sync python scripts/check_recovery.py
python3 scripts/check_docs.py
python3 scripts/check_secrets.py
```

Without the opt-in flags, ordinary pytest explicitly skips database suites. Use `-m 'not integration'` for 45 unit cases; it deselects rather than claims integration coverage. Acceptance requires all three gates and, for the complete 179-case suite, all three opt-in flags plus the recorded disposable auth database. Once enabled, unavailable PostgreSQL is a failure, never a mock/SQLite fallback. The dedicated CI job uses `check_integration.py`, which forces opt-in and also fails on skipped/missing/unsuccessful results or a case count other than nine. Use that wrapper for acceptance; update its expected count deliberately when the database suite changes. Its six unit tests use synthetic reports and provide no database proof. The separate `check_auth_integration.py` requires exactly60 auth cases; `check_tenant_integration.py` forces tenant opt-in and requires exactly65 real tenant cases with zero skips. The full179-case command needs all three flags and the recorded disposable DB; six new synthetic-report cases test that gate. CI runs actual Alembic upgrade/downgrade/re-upgrade in the empty disposable database before auth tests, then guarded cleanup; no app data is reset. Workflow inspection and local wrapper execution are not remote GitHub Actions evidence. HTTP unit tests and frontend fetch fixtures are mocked and cannot establish end-to-end connectivity. The connectivity script needs both live servers. The recovery script creates a unique temporary probe schema as the migrator, verifies data through a container restart, checks runtime readiness and removes only its own probe. Run it only on the local development database; it restarts that service. It tests restart persistence, not backup/restore or tenant isolation.

### Persistence when Docker requires user-operated sudo

Keep the same root working directory, configuration and ignored `.cache/` state throughout both phases. Prepare over TCP, without Docker access:

```bash
.venv/bin/python scripts/check_recovery.py --prepare
```

The helper commits a marker in a unique probe schema, saves the server start time and writes private state under `.cache/p11-persistence-probe.json`. It refuses to overwrite a pending probe. The user then runs this **single command** in an ordinary terminal:

```bash
sudo docker restart evidoc-postgres-1
```

After PostgreSQL accepts connections again, verify over TCP:

```bash
.venv/bin/python scripts/check_recovery.py --verify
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
- Python missing: install the requested 3.13 interpreter through uv when network is available; do not claim testing under another Python proves the target.
- Port conflict: check local ports 55432/8000/5173; Vite uses strictPort to prevent an unnoticed proxy mismatch. Coordinate port changes across Compose/settings/proxy.
- Readiness 503: verify Compose health, secrets match the persistent volume, offline identity provisioning and migrations completed, and both restricted-role grants exist. Health intentionally omits diagnostic details/secrets; inspect only safe local status.
- Protected `.git`: the sandbox shows a synthetic read-only placeholder. Sanctioned host execution sees the actual writable checkout and permits normal local Git initialization/checkpointing. Do not delete/replace the sandbox mount, redirect metadata or change ownership. If the approved host path is unavailable, use an ordinary user terminal for the local checkpoint; do not create a remote or push.

## Private document storage and manual recovery

Defaults are documented in .env.example: `.storage/documents`, private0700/0600,2MiB per UTF-8 TXT/Markdown original,64MiB aggregate original/staging budget. Existing .env files need no rewrite; settings supply defaults. Never place storage in frontend/public or change permissions to bypass refusal. Storage is database-bound; browser fixtures use a separate ignored root. No file bytes/names/credentials in browser storage, URL or logs.

After a crash or logical deletion, use the bounded offline workflow in [documents](documents.md#cross-resource-consistency-and-recovery): `.venv/bin/python scripts/reconcile_documents.py --limit 100`, repeat with its opaque next_cursor when needed. Existing private migrator assumes only the restricted cleanup role; API never loads that credential. Exit1 means a fault/missing blob/observed overdue obligation requiring investigation. Do not delete directories/volumes to repair it. Physical purge target24h requires the local operator; no scheduler, production deadline or backed-up restore guarantee exists. Immediate tombstone denial remains active throughout.

Real PostgreSQL, Chrome, loopback servers, Starlette TestClient and Git metadata changes may require sanctioned host execution because the Codex sandbox can restrict sockets/event-loop wakeups or Git writes. Use the exact same commands in an ordinary terminal if that execution path is unavailable; do not weaken a test or policy. Remote GitHub Actions and human accessibility/TLS/restore verification remain separately reported NOT RUN.


## P2.2a extraction verification and maintenance

No new role/password/package/system service is needed after the existing restricted document role is provisioned. First run the new migration in the recorded disposable fixture and all54 real extraction cases; only then apply `uv run --no-sync alembic upgrade head` to the main database and audit it. Never reset/seed main data. Keep `auth_test_database.py` private state until all regression/gate/browser checks and guarded cleanup finish; shared fixtures must be tested sequentially, not in concurrent pytest processes.

Dedicated gates require foundation9/auth60/tenant65/documents80/extraction54 real cases, with zero skipped. The extraction gate compares the complete reviewed classname/name manifest and rejects equal-count substitutions. The local full suite requires all five flags shown above. Unit-only runs intentionally exclude integration and are not database evidence. CI calls all gates, the extraction catalog audit and the four actual Chrome suites; remote GitHub Actions execution is separately NOT RUN.

After backend gates, prepare only the recorded browser identities and run installed system Chrome (no download):

```bash
uv run --no-sync python scripts/prepare_browser_identity.py
uv run --no-sync python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
uv run --no-sync python scripts/cleanup_document_browser.py
uv run --no-sync python scripts/auth_test_database.py drop
```

Browser storage intentionally remains `.cache/p2.1/browser-storage` so the original document security journeys retain their exact private-file probes. Reports for all four suites are under ignored `.cache/p2.2a`; they contain fictional fixture data and are not published. The committed validation JSON is sanitized and machine-derived.

The existing offline `uv run --no-sync python scripts/reconcile_documents.py --limit 100` now also returns `extractions_recovered/extractions_purged` counts, redacts deleted derived text before original purge and fails stale running attempts after60s. Existing migrator assumes only the non-owner cleanup role; no runtime maintenance credential. Continue with `--after <next_cursor>` as needed. The24h target still requires operator action. No scheduler, PDF/DOCX, chunk/embedding/citation/history/backup-deletion enforcement is included. Bounds and source-health limitations are in [extraction](extraction.md).
