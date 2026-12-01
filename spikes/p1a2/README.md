# P1.A.2 isolated authentication experiment

Authorized 2026-12-01. P1.1 stays approved; P1.2 is unauthorized. Stage A must pass before security code is exercised. Root dependencies, API routes and database configuration remain unchanged. The independent lock here installs only into ignored `.cache/p1a2/venv`.

## Fixture privileges, provisioning and cleanup plan

This plan precedes provisioning. Use the existing local PostgreSQL over TCP. Offline fixture provisioning alone reads the existing private postgres bootstrap credential; neither the experimental app nor tests receive that credential. No Docker/sudo operation is needed.

Create a unique `evidoc_p1a2_<12 hex>` schema and three uniquely suffixed roles: a NOLOGIN owner, a restricted LOGIN identity, and a restricted LOGIN business reader/writer. All lack SUPERUSER, CREATEDB, CREATEROLE, REPLICATION and BYPASSRLS; login roles are NOINHERIT and cannot SET ROLE to the owner or existing privileged roles. Generate separate private credentials in ignored `.cache/p1a2/fixture.json`, mode 0600. Refuse to overwrite a pending fixture.

The owner owns only the experiment schema/tables/functions. Identity receives schema USAGE and user/session/preauth CRUD only, no DDL/TEMP/TRUNCATE/tenant access. Business receives only SELECT/UPDATE on a synthetic counter fixture and EXECUTE on a fixed-search-path boolean session-validity function; it cannot read password/token tables. Runtime roles never receive provisioning credentials. All default PUBLIC schema/function privileges are revoked. Provisioning disables password-bearing SQL/error statement logging on its own admin connection.

Stage A creates the official adapter's disposable user table and proves restricted CRUD/rollback/cleanup plus the unchanged sync foundation interface. Only after it passes, explicitly provision the experiment's session/preauth/counter tables and a narrow validity function. This is an explicit disposable test fixture, not a production migration or tenant/RLS implementation.

The Stage B lifecycle fixture also installs an owner-defined trigger on this disposable users table: deactivation or password-hash change revokes that user's sessions in the same database transaction. A fixed-search-path SECURITY INVOKER trigger function uses the identity role's existing session UPDATE permission; it grants no escalation. Login locks/rechecks the user before session issuance so concurrent credential changes cannot leave a newly issued stale session. Cleanup drops the test users table/trigger, then this known function.

Cleanup closes/disposes test pools, drops only known experiment tables/functions, then its schema without CASCADE. Revoke only the fixture roles' database CONNECT grants and drop those roles. Delete only the fixture's private local state after successful cleanup. Never drop an existing schema/database, change existing role memberships, remove a volume or run a reset. Failed provisioning retains enough private state for safe cleanup; name validation and exclusive file creation guard collisions.

## Isolated commands

Run from repository root. Supply `UV_CACHE_DIR="$PWD/.cache/uv"` and `UV_PROJECT_ENVIRONMENT="$PWD/.cache/p1a2/venv"` to the current `.cache/bin/uv` for lock/sync under `--project spikes/p1a2`. The original `.venv` remains the foundation environment. Experimental commands use `PYTHONPATH=spikes/p1a2:backend/src` and `.cache/p1a2/venv/bin/python`; PostgreSQL/TCP tests require sanctioned host execution or an ordinary terminal outside the restricted sandbox.

Runtime/security/concurrency results, reproduction and measurements will be recorded in the P1.A.2 report. No experimental route is mounted on the foundation or served publicly.

## Verified outcome and reproduction

Recommendation **A — ADOPT CANDIDATE FOR REVIEW**, not main-application adoption. Final suite: **57 passed, 0 failed, 0 skipped**. All fixture schemas/roles/private state have been removed. Exact installed versions, tests, measurements and cleanup evidence are in results; full analysis is in docs/reports/P1.A.2-authentication-compatibility-report.md. Public Strategy (50 lines), manager authenticate override (33 lines), CSRF orchestration and the database invalidation trigger are owned experimental integration work requiring review.

The following commands are for a deliberate local reproduction. Run from the repository root, stop on any failed stage, and retain the same private fixture state until cleanup. Do not point these at another database or existing schema. Network/TCP operations require sanctioned host execution or an ordinary terminal. No Docker access is needed for the already-running server.

Install from the independent committed lock (the original resolution used uv lock with the same project/interpreter):

```bash
UV_CACHE_DIR="$PWD/.cache/uv" UV_PROJECT_ENVIRONMENT="$PWD/.cache/p1a2/venv" .cache/bin/uv sync --project spikes/p1a2 --locked --python "$PWD/.venv/bin/python"
export PYTHONPATH="$PWD/spikes/p1a2:$PWD/backend/src"
```

Provision only Stage A and run its mandatory gate:

```bash
.cache/p1a2/venv/bin/python -m evidoc_auth_spike.fixture provision
.cache/p1a2/venv/bin/python -m pytest -c spikes/p1a2/pyproject.toml spikes/p1a2/tests/test_stage_a.py
```

**Continue only if all three Stage A tests pass.** Then provision the explicit security fixture, run the complete suite and optionally collect fresh diagnostics:

```bash
.cache/p1a2/venv/bin/python -m evidoc_auth_spike.fixture security
.cache/p1a2/venv/bin/python -m pytest -c spikes/p1a2/pyproject.toml spikes/p1a2/tests --junitxml=.cache/p1a2/results.xml
.cache/p1a2/venv/bin/python -m evidoc_auth_spike.measure
```

Expected 57 test passes, zero skips. Measurements have no invented pass threshold and will vary with the machine/background load. Fixture seeding deletes only synthetic rows inside its unique schema; do not run simultaneous independent test/measurement processes against the same fixture. Tests themselves exercise deliberate concurrent requests using controlled barriers.

Run the unchanged foundation in its own environment, and the type/lint checks:

```bash
EVIDOC_RUN_DB_TESTS=1 .venv/bin/pytest
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
.cache/p1a2/venv/bin/mypy --config-file spikes/p1a2/pyproject.toml
```

Cleanup even after a failed later stage (this removes only the fixture's own known objects):

```bash
.cache/p1a2/venv/bin/python -m evidoc_auth_spike.fixture cleanup
.venv/bin/python scripts/check_database.py
```

Never copy private fixture state or raw database/HTTP logs into reports. Prototype rate limits are per-process guards, not deployment policy. HTTPS cookie tests use an HTTPS ASGI origin, not a real browser/TLS server; only loopback permits the separate non-Secure local HTTP profile. Session CSRF bootstrap rotates its token, so another tab's older token fails and must be fetched again. Existing bytes delivered before revocation cannot be recalled; sync validity checks define the final database authorization boundary. No production registration/reset/admin UI, tenant schema/RLS or provider was added.
