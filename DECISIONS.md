# Engineering decisions

## P1.A.2 — isolated candidate recommended for review (2026-12-01)

User confirmed the earlier OPTION B and authorized a separate environment/lock with SQLAlchemy 2.0.58, FastAPI Users 15.0.5 and official adapter 7.0.0. Keep the production environment on 2.1.8. Stage A succeeded before security work; the final 57-case real PostgreSQL/ASGI suite passed without skips, including cancellation after session insertion before commit. The original 31 foundation cases and strict typing also pass under both ORM versions. No private adapter methods or dependency bounds were overridden.

Recommendation **A — ADOPT CANDIDATE FOR REVIEW**, not adoption authority. Tested custom boundaries are a 50-line digest Strategy and 33-line public UserManager.authenticate override (including spacing/docstrings), plus explicit CSRF/HTTP orchestration. The manager override uses the library password helper and official user adapter, offloading Argon2 to two workers. This extra hook is a documented departure from the original two-boundary estimate, and must be reviewed/maintained against the exact pin.

Official adapter password-upgrade commits occur in a separate request-owned credential session before the atomic preauth-consumption/session-issuance transaction. A disposable SECURITY INVOKER trigger revokes sessions on deactivation/hash changes in the same transaction; a user-row lock and verified-hash recheck close issuance races. Sync business code receives only frozen UUIDs and uses a narrowly granted validity function within READ COMMITTED transactions, rechecking before completion. Independent pools confer no distributed atomicity; revocation after the final check or bytes already delivered cannot be recalled.

Documented plans preceded privileged offline fixture provisioning. Neither test login role had DDL/ownership/escalation; no runtime admin credential. Fixture schema/roles/state were explicitly removed and catalog absence verified. Measured final local hash/verify medians 96.092/95.441 ms; eight concurrent login median 451.478 ms, whole-process Linux RSS peak 221.816 MiB. Small ASGI samples, not deployment benchmarks.

Maintenance mode, current adapter's <2.1 bound, the public credential override and invalidation trigger create real owned work. A future 2.1 upgrade requires an officially supported adapter and rerunning this matrix; no permanent fork or metadata override is selected. Authlib OIDC remains a separately reviewed alternative with provider operations and local-session/CSRF/disable propagation still to prove; no IdP deployed. Full evidence, limitations and reproduction: [P1.A.2 report](docs/reports/P1.A.2-authentication-compatibility-report.md). P1.2 remains unauthorized.

## P1.A — proposed revision, not adopted (2026-11-30)

P1.1 is approved and P1.A authorized by the user's new attachment. Its instruction to stop on serious architectural incompatibility governs this assessment. Current FastAPI Users 15.0.5 uses official SQLAlchemy adapter 7.0.0, whose published wheel requires sqlalchemy[asyncio]>=2.0.0,<2.1.0. The approved installed foundation is 2.1.8; uv independently reports no solution. Public Strategy read/write/destroy methods could support digest-only sessions, but this does not remove the persistence-adapter conflict. No dependency override, custom adapter, foundation downgrade or authentication implementation was adopted.

Recommendation **OPTION B — REVISE DESIGN**, not a positive security finding. A temporary metadata-only control holding other foundation versions fixed resolves with SQLAlchemy 2.0.58. Propose a separately approved isolated P1.A continuation on that supported family, running all credential/session/CSRF/cancellation/async-to-sync cases plus foundation regressions. It must not run two ORM versions in a single process or implicitly downgrade the foundation. Review a unified application ORM version only after real evidence. If this revision is declined or fails, revisit the already-approved Authlib OIDC fallback with an explicitly approved provider; no provider deployed or alternative adopted here.

FastAPI Users remains in maintenance mode with security/dependency maintenance promised; 15.0.5 was published 2026-03-27. Its pwdlib pin is 0.3.0 despite a newer 0.4.2 release. Official adapter commits internally, and manager password work is synchronous inside async authentication: future cleanup/transaction ownership, bounded CPU scheduling, latency/RAM and cancellation need explicit proof. Current source inspection is not runtime compatibility or production authentication assurance. All requested authentication security cases are NOT RUN. Full findings, primary sources and reproduction: [P1.A report](docs/reports/P1.A-authentication-feasibility-report.md).

## P1.1 — foundation boundaries (2026-11-13)

Keep the Phase 0.1 modular monolith and approved preferred stack. Add only `api`, `core` and `persistence` backend modules actually needed for health/configuration/connectivity. No authentication, identity pool, worker, full tenant schema or ML dependencies. Historical Phase 0 documents remain design/review snapshots; current authorization is recorded in PROJECT_STATE.md and AGENTS.md.

## P1.1 — restricted readiness

Liveness makes no database call. Readiness checks the expected runtime role, privileged flags/membership and exact migration baseline through a bounded SQLAlchemy pool; unavailable/unmigrated/incorrect identity returns a generic 503. It is a foundation probe, not a full role audit. Real integration tests additionally exercise forbidden DDL/TEMP/TRUNCATE/SET ROLE and vector version.

Database/bootstrap uses NOLOGIN owner, separate NOINHERIT migrator and minimal runtime grants. pgvector is installed by bootstrap only; no runtime extension installation or automatic escalation. The application receives no migrator/admin credential. PostgreSQL 18 volume layout follows the pg18 image, requiring actual container validation.

## P1.1 — configuration, errors and diagnostics

Use Pydantic settings and SecretStr, reject placeholder passwords/privileged usernames/real inference, build SQLAlchemy URL without string interpolation. Generate ignored local secrets with restrictive permissions; never print them. Allowlisted JSON logs omit query strings and exception text; start Uvicorn with access logging disabled. Local/test environments only: no unsupported production-mode claim.

## P1.1 — dependency verification blocked

Retain intended Python 3.13, Node 24 and current API/SQLAlchemy/Vite/TypeScript families rather than silently downgrade to cached packages. Additional Node 24.16.0 was detected. Official documentation and registry metadata were reviewed. Initially registry DNS failed and Python 3.13 was absent; cached Ruff 0.15.14 allowed preliminary source checks while provisioning was blocked. Subsequent results below supersede those initial limitations.

Sanctioned registry access subsequently recovered. Both real dependency locks/installations passed. Backend tests (11), mypy and Ruff passed with FastAPI 0.162.7, SQLAlchemy 2.1.8 and Pydantic 2.14.3; frontend typecheck/five tests/build passed with React 19.3.1, Vite 8.3.8 and TypeScript 7.0.2. Database image/action identities are verified/pinned; container execution remains blocked. No fabricated lock/digest or silent cache-driven downgrade. CI checks prerequisites and has not run remotely. The initial uv selected Python 3.13.9; current isolated uv 0.13.8 is now required to avoid a stale download catalogue during reproduction.

The installed Starlette 1.10.0 TestClient deprecated legacy HTTPX. Replaced that dev dependency with HTTPX2 2.16.0 through its supported import path and reran all tests without the deprecation warning. This is a tested foundation compatibility correction, not an authentication change. No product provider SDK/AI inference integration was added.

## P1.1 — protected Git

`git init --initial-branch=main` failed on read-only `.git`. Do not remove protected metadata or redirect Git metadata elsewhere to bypass the restriction. No local commit exists; finish in an approved writable checkout. Remote creation/push/publication remain unauthorized.

## P1.1 recovery — diagnosed environment and strict database CI

The earlier Git failure was limited to a synthetic read-only sandbox mount. Sanctioned host execution sees the same owner-writable checkout without that placeholder; normal Git initialization succeeded there. Use this approved path without removing protected mounts, redirecting metadata or changing ownership. The local checkpoint is subject to source/ignore/staged secret checks; no remote action is authorized.

Host Docker service/socket are active, but the actual socket is root:docker 0660 and USER is not in group docker. Sandbox remapping showed nobody:nogroup and additional read-only mounts; those observations alone could not diagnose host permission. Host execution confirms a real Unix permission blocker in addition to sandbox restrictions. No WSL, sudo, daemon/config/socket/group changes, container starts or volume resets during recovery. Stop for the user's confirmation of approved host access before database execution.

Split CI into source checks and a dedicated real-PostgreSQL integration job. Its wrapper forces database opt-in and rejects nonzero pytest exits, fewer/more than nine cases, any skipped/failed/error cases, or missing/malformed reports. Six synthetic report tests prove the gate only. Extend the existing ownership integration case to inspect application-schema ownership and effective CREATE privileges; retain the nine-case database baseline. These are P1.1 verification corrections, not database acceptance evidence.

## P1.1 final verification — direct TCP and user-operated restart

User-operated Docker startup is sufficient for direct database verification; do not require daemon access for SQL tests. Default sandbox TCP raises EPERM, while sanctioned host execution reaches PostgreSQL 18.7/pgvector 0.8.7 at the documented port. Existing Alembic baseline, runtime/migrator separation, non-owner privileges, all nine real database cases and real HTTP/proxy readiness passed. No product implementation defect was found.

Extend the existing recovery helper with --prepare/--verify phases: commit a unique marker and record pg_postmaster_start_time before the user's restart, then independently require changed start time, persisted marker and runtime readiness. Save owner-private ignored state, reject arbitrary schema identifiers, keep failed manual probes for retry and clean only its own objects on success. Existing default CI Docker restart remains available and also requires changed server start time. Five unit cases cover saved-state validation. User ran sudo docker restart evidoc-postgres-1; Codex executed no privileged command or Docker/group/permission change. The real probe and post-restart nine-case gate passed. PASS recommendation is for P1.1 local foundation only, pending independent review; remote CI execution and later milestones remain unauthorized/not run.
