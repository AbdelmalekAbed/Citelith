# Workspace API and tenant isolation — P1.3a

Current P2.1 status (2026-12-11): P1.3b was approved locally; secure TXT/Markdown originals are implemented, PASS recommended awaiting independent review. The historical contracts/evidence below remain valid for their original scope; [documents](documents.md) and the [P2.1 report](reports/P2.1-secure-document-foundation-report.md) describe new document RLS/storage/UI and current270/70/14 regressions. No extraction/RAG/member administration/deployment.


P1.3a is approved for local development; P1.3b adds a [workspace frontend](workspace-frontend.md), awaiting review. Read the [report](reports/P1.3a-tenant-isolation-report.md), [decisions](../DECISIONS.md) and [pre-migration permission plan](decisions/P1.3a-tenant-plan.md). P1.2b is approved; current scope is P1.3a only. No documents, inference/RAG, member administration or deployment.

## API

Authenticated same-origin endpoints under `/api/v1`:

| Method/path | Contract |
| --- | --- |
| POST /workspaces | JSON `{name}` only; validated session, trusted Origin/Referer, X-CSRF-Token and UUID Idempotency-Key. Returns201 with `{id,name,status,role,created_at}` and initial owner; replay200. |
| GET /workspaces | Own accessible active workspaces; query `limit` (1–100, default20), `after` UUID; `{items,next_cursor}`. No foreign totals or membership lists. |
| GET /workspaces/{workspace_id} | Same minimal fields and caller role; active session/membership/workspace required. Unknown/inaccessible both generic404; malformed UUID422 without echoed input. |

`/auth/me` remains the approved UUID-only contract. Actor/role/user fields from clients never establish authorization; create extra fields rejected. Responses use no-store/request IDs and generic problem errors. POST uses the existing HttpOnly-cookie/source/session-CSRF model, not a new token/identity scheme. Backend stays synchronous psycopg for business transactions; async identity dependency yields only frozen Actor UUIDs.

A caller must generate and retain one UUID idempotency key for a creation intent, including uncertain outcomes. It is unique per creator, persists with the workspace and is not a bearer credential. Same key/normalized name returns a fresh currently authorized result; different name409. Archived/inaccessible replay gives generic409 rather than replaying private cached JSON. Concurrent requests yield one workspace and owner. Different keys express different authorized intents, even with the same display name. No automatic POST retry after ambiguous transport/5xx; explicitly recheck/reuse the original key. P1.3b now implements the explicit creation/recovery workflow; backend contracts remain unchanged.

## Entities and lifecycle

`evidoc.workspaces`: UUID primary key, bounded name, active/archived status, created/updated/archive timestamps, creator FK and actor-scoped creation key. `evidoc.memberships`: UUID identity, workspace/user FKs and unique pair, owner/admin/member role, active/revoked timestamp consistency, lifecycle timestamps and user/active/workspace index. No nullable workspace identity or implicit tenant. The owner invariant counts active owner memberships; privileged global account deactivation is not an ownership transfer and future account administration must handle dormant owners explicitly. Inactive users cannot authorize requests through session validation. Hard user deletion is restricted while referenced; deleting a workspace is privileged and cascades its memberships only, never exposed by this API.

A deferred constraint trigger enforces an active owner for every active workspace before commit. A workspace-specific transaction advisory lock serializes concurrent owner removal; exactly one of two last-owner removals can commit. Identity/provenance reparenting is rejected. Runtime cannot UPDATE/DELETE/change status/roles; archival/revocation in tests is privileged fixture mutation only. Updated_at fields are reserved lifecycle metadata; no public edit API or automatic timestamp-updating administration contract is claimed. Future transfers/bulk membership operations must review lock ordering, last-owner races and role boundaries explicitly.

## Permissions and policies

NOLOGIN evidoc_owner owns both tables. Business evidoc_runtime has SELECT and only necessary INSERT columns. No UPDATE/DELETE/TRUNCATE/DDL/TEMP or privileged SET ROLE. Identity login cannot read tenant tables. Both tables ENABLE and FORCE RLS, with explicit SELECT/INSERT/UPDATE/DELETE policies. Restrictive ALL policy requires valid session/actor and explicit mode; permissive command policies then apply exact row checks. UPDATE/DELETE have false policies as well as absent grants; tests temporarily grant only these ordinary DML privileges in the disposable DB to verify policies still return zero affected rows, then revoke immediately. No main privilege widening.

Safe UUID context accessor returns NULL for absent/empty/malformed values. Trusted server transactions bind `app.actor_id`, `app.session_id`, `app.workspace_id`, `app.access_mode`, `app.creation_key` via parameterized transaction-local set_config. Default mode is absent/denied:

- discovery: explicit pre-selection path, own active memberships and accessible active workspaces only; no workspace selector required.
- workspace: exact selected workspace plus active session/user/membership and workspace status.
- bootstrap: one actor/key/workspace tuple; only own initial owner membership and new workspace insert. No arbitrary user/role append. Deferred owner constraint prevents an orphan commit.

A new NOLOGIN/non-owner evidoc_policy_fn has only necessary-column SELECT and explicit read policies, never table ownership/BYPASSRLS/password access. `membership_ok`/`initial_owner_allowed` return booleans only; a trigger function enforces owner invariants. All SECURITY DEFINER paths are pg_catalog,pg_temp, tables qualified, PUBLIC EXECUTE revoked; no dynamic SQL or user-selected relations. Runtime can execute only the two boolean helpers. Helper obtains the existing boolean session-validity capability, not identity rows. Temporary CREATE for function transfer is revoked transactionally. Owner SET capability is offline only. Explicit helper policies prevent recursive membership RLS without bypassing it.

## Transactions, revocation and pooling

Tenant repositories require Actor and explicit mode, check session at entry/final gate, and membership at selection/final delivery eligibility. RLS reevaluates each statement under READ COMMITTED. Revocation committed before the final check denies/rolls back; final-check-to-commit/delivery ordering cannot recall already authorized bytes. No distributed transaction between identity/business pools or universal instantaneous revocation claim.

Business pool reset first rolls back, clears ROLE/ALL session settings outside a transaction, restores three-second statement timeout/READ COMMITTED and returns a clean connection. Failure invalidates the physical connection. Real tests commit malicious session-level settings then alternate tenants through one connection, plus rollback, exception, running pg_sleep cancellation and reset failure. Identity pool never receives app tenant context; ORM state is not shared across pools/threads.

**Trust limit:** custom settings can be forged by code with arbitrary runtime SQL and a known valid internal actor/session pair. A controlled fixture test demonstrates this. They are not cryptographic credentials. RLS protects ordinary query/filter mistakes under trusted parameterized server code, not arbitrary SQL injection or a compromised application. Table owners can alter policies despite FORCE; superusers/BYPASSRLS bypass; TRUNCATE and referential/unique checks are outside ordinary RLS visibility. Generated IDs/creator-scoped keys, restricted grants and generic API errors limit exposure; no broad SQL-compromise protection claimed.

## Setup and verification

Existing local PostgreSQL only; no Docker daemon access needed once running. Initialize existing private secrets normally; new helper is NOLOGIN and needs no secret. Before migration on a fresh/existing instance:

```bash
uv run --no-sync python scripts/provision_identity_role.py
uv run --no-sync python scripts/provision_tenant_role.py
uv run --no-sync alembic upgrade head
uv run --no-sync python scripts/check_auth_database.py
uv run --no-sync python scripts/check_tenant_database.py
```

Alembic0003 follows0002. Downgrade destroys tenant tables/data: never run it on main without separate explicit permission. Empty upgrade/downgrade/re-upgrade was verified only in the recorded disposable DB, before main upgrade. NOLOGIN role may remain after downgrade; provisioning and schema lifecycle are separate.

```bash
uv run --no-sync python scripts/auth_test_database.py create
EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 EVIDOC_RUN_TENANT_TESTS=1 uv run --no-sync pytest
uv run --no-sync python scripts/check_tenant_integration.py
uv run --no-sync python scripts/check_auth_integration.py
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/prepare_browser_identity.py
uv run --no-sync python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
uv run --no-sync python scripts/auth_test_database.py drop
```

Expected179 total backend (134 real PostgreSQL/45 unit), tenant65/auth60/foundation9 gate counts and no skips; 51 frontend cases and ten Chrome journeys (six existing auth/four workspace). Gates force opt-in and reject skipped/missing/error/malformed results. New gate's six synthetic XML tests prove report validation only, not PostgreSQL. CI wiring is inspected/locally executed; GitHub Actions NOT RUN. Do not run suites concurrently against their shared recorded DB; backend fixtures reseed only it. Browser identity preparation runs last. Admin/migrator are used only for disposable setup/mutations/inspection; isolation statements execute actual restricted-role credentials. Cleanup verifies recorded DB ownership/matching private browser state; never FORCE/drop/reset main/volumes.

## Future boundaries

No future document/table isolation is established. Every document/job/conversation table must add non-null workspace identity, composite parent FKs/uniqueness, forced RLS, WITH CHECK, lifecycle/generation/deletion and adversarial real-role tests. Tenant administration/frontend/provider budgets, public deployment/TLS/proxy/CSP/body limits, distributed abuse quotas and operational backup/restore remain separate authorized work. No main demo organizations were seeded. Existing [browser/auth guide](frontend-authentication.md) remains applicable.

Primary references: [PostgreSQL18 RLS](https://www.postgresql.org/docs/18/ddl-rowsecurity.html), [CREATE POLICY](https://www.postgresql.org/docs/18/sql-createpolicy.html), [function security](https://www.postgresql.org/docs/18/sql-createfunction.html), [SQLAlchemy reset](https://docs.sqlalchemy.org/en/20/core/pooling.html#custom-reset-on-return-schemes).
