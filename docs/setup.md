# Local setup and verification

## P1.A compatibility gate

Historical finding below remains true for the unchanged main environment. User authorized P1.A.2 on 2026-12-01: a separate 2.0.58 candidate has now passed its isolated runtime/security tests. Use only the independent [P1.A.2 instructions](../spikes/p1a2/README.md) and [report](reports/P1.A.2-authentication-compatibility-report.md); do not install its dependencies into the main environment or mount its routes. The candidate awaits review, and P1.2 remains unauthorized.

P1.1 is approved. P1.A currently stops before executable authentication work: official FastAPI Users SQLAlchemy adapter 7.0.0 requires SQLAlchemy <2.1, while the installed/locked foundation uses 2.1.8. Do not install experimental packages into this environment, override metadata or downgrade the foundation automatically. Diagnostic inputs are under spikes/p1a; the [P1.A report](reports/P1.A-authentication-feasibility-report.md) provides exact resolver commands, findings and the proposed revision. The SQLAlchemy 2.0.58 control is metadata-only, not application setup or a tested authentication path.

## Current verification status

P1.1 is approved by the user's 2026-11-30 authorization. Its local verification passed PostgreSQL 18.7, pgvector 0.8.7, Alembic, all nine real database tests and direct/proxy readiness HTTP 200. An isolated marker survived the user's normal container restart; changed PostgreSQL start time and runtime recovery were independently verified. Database tests need no Docker access when PostgreSQL is already running. Sandbox TCP restrictions may require sanctioned host execution. See [P1.1 verification evidence](reports/P1.1-final-verification-report.md); its awaiting-review status is historical.

## Environment

Recommended Windows environment: WSL2 Ubuntu, VS Code Remote WSL, checkout in the Linux filesystem (for example `~/src/evidoc`), Docker Desktop WSL integration. All project commands below run in Bash inside WSL/Linux, from repository root unless stated otherwise. Windows setup of WSL/Docker Desktop itself is outside these commands. Do not start a second Docker daemon inside WSL when using Docker Desktop.

Required: Python 3.13, uv >=0.13.8,<1, Node 24.16.0 (see `.nvmrc`), npm, Git, Docker Engine and Compose v2+. Confirm version availability/security patches before installing; no ML model/GPU is required. The assessed environment was native Ubuntu 24.04 with only Python 3.12.3 initially available, default Node 22.16.0 and an additional Node 24.16.0 installation. It was not WSL. Initial uv 0.9.13 had a stale Python download catalogue; uv 0.13.8 was subsequently installed in the ignored project tool cache. Use an updated uv and refresh the Python patch rather than assuming an old install is current.

## First setup and dependency resolution

In this existing workspace, the current uv was installed under ignored `.cache/bin`; select it with `export PATH="$PWD/.cache/bin:$PATH"` before uv commands. A fresh checkout must provide uv >=0.13.8 separately; the cache is deliberately not committed. The initial system uv 0.9.13 does not satisfy the project requirement.

```bash
python3 scripts/init_local.py
# If nvm is installed:
nvm install
nvm use
uv python install 3.13 --upgrade
# One-time, after registry access is available; review and commit generated locks:
uv lock
npm --prefix frontend install --package-lock-only --ignore-scripts
# All later installs must use the reviewed locks:
uv sync --locked
npm --prefix frontend ci --ignore-scripts
```

`init_local.py` creates `.env` and `.secrets/` with generated local credentials and owner-only permissions. It does not print/overwrite them. Never paste these files or `docker inspect` environment output into reports. `.env.example` is a placeholder template and must fail configuration validation until populated. Keep the root working directory when starting the backend/migrator because local paths are root-relative. Do not export migration/admin passwords into the application environment.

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
uv run --no-sync alembic upgrade head
uv run --no-sync alembic current
uv run --no-sync python scripts/check_database.py
```

Postgres publishes only to `127.0.0.1:55432`; local applications use that address. Database name is `evidoc`. The PostgreSQL 18 volume mounts the parent `/var/lib/postgresql` path. Initialization creates only roles, private schemas and vector extension; Alembic creates only its metadata table/revision. Initialization is one-time on an empty volume: restarting does not rotate passwords or rerun SQL. Do not delete a volume to repair a credential mismatch. Keep original credentials, or perform a separately reviewed rotation with the database administrator.

The official container entrypoint starts with root bootstrap and drops to postgres. Our small wrapper reads owner-only role-secret files before that drop, since local Compose bind-backed secrets do not portably remap ownership. The sourced init script clears those transient variables after role provisioning. The running database now has the expected roles, schemas and extension; Codex verified them over TCP after user-operated startup. Do not set executable mode on `infra/postgres/init.sh`; it must remain sourced by the official entrypoint. Do not enable shell tracing or SQL statement logging during secret provisioning.

`evidoc_owner` is NOLOGIN and owns the database/application schema. `evidoc_migrator` is NOINHERIT and explicitly switches to owner only in the migration command. `evidoc_runtime` has CONNECT, schema USAGE and SELECT on Alembic metadata, with no ownership, CREATE, TEMP, TRUNCATE, superuser/BYPASSRLS or privileged role membership. The backend accepts only this runtime username. Future identity/worker roles, tenant tables and RLS belong to later authorized milestones. This bootstrap is local-only and does not prove tenant isolation.

## Start the application

Terminal 1, repository root:

```bash
uv run --no-sync uvicorn evidoc.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
```

Terminal 2, repository root:

```bash
npm --prefix frontend run dev
```

Open `http://127.0.0.1:5173`. The Vite proxy forwards same-origin `/api` to port 8000. Backend base is `/api/v1`; liveness `/api/v1/health/live`, readiness `/api/v1/health/ready`, OpenAPI UI `/api/docs`. Readiness requires the restricted runtime identity and expected Alembic revision, not merely a responding process. Liveness stays available when Postgres fails. Nothing here claims production serving: `vite preview` does not provide the development API proxy; a deployment reverse proxy is later scope.

Use `--no-access-log`: Evidoc emits allowlisted structured request IDs/status/timing without URLs, query strings, credentials or exception bodies. Do not turn on SQL echo or copy raw configuration into issue reports. Browser service states distinguish loading, dependency-unready, disconnected and unexpected response; no later workflow is exposed.

## Checks

```bash
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync mypy
uv run --no-sync pytest -m 'not integration'
EVIDOC_RUN_DB_TESTS=1 uv run --no-sync pytest
EVIDOC_RUN_DB_TESTS=1 uv run --no-sync pytest -m integration
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/check_database.py
npm --prefix frontend run typecheck
npm --prefix frontend test
npm --prefix frontend run build
python3 scripts/check_connectivity.py
uv run --no-sync python scripts/check_recovery.py
python3 scripts/check_docs.py
```

Without `EVIDOC_RUN_DB_TESTS=1`, ordinary pytest runs explicitly skip real DB tests. Once enabled, unavailable PostgreSQL is a failure, never a mock/SQLite fallback. The dedicated CI job uses `check_integration.py`, which forces opt-in and also fails on skipped/missing/unsuccessful results or a case count other than nine. Use that wrapper for acceptance; update its expected count deliberately when the database suite changes. Its six unit tests use synthetic reports and provide no database proof. HTTP unit tests and frontend fetch fixtures are mocked and cannot establish end-to-end connectivity. The connectivity script needs both live servers. The recovery script creates a unique temporary probe schema as the migrator, verifies data through a container restart, checks runtime readiness and removes only its own probe. Run it only on the local development database; it restarts that service. It tests restart persistence, not backup/restore or tenant isolation.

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
- Readiness 503: verify Compose health, secrets match the persistent volume, migration completed and runtime grants exist. Health intentionally omits diagnostic details/secrets; inspect only safe local status.
- Protected `.git`: the sandbox shows a synthetic read-only placeholder. Sanctioned host execution sees the actual writable checkout and permits normal local Git initialization/checkpointing. Do not delete/replace the sandbox mount, redirect metadata or change ownership. If the approved host path is unavailable, use an ordinary user terminal for the local checkpoint; do not create a remote or push.
