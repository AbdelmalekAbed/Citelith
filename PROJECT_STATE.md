# Evidoc project state

Date: 2026-12-01 (Africa/Tunis). Codex is the sole implementation agent.

## Current milestone — P1.2a integrated authentication foundation

- Authorized by the user's 2026-12-01 P1.2a attachment, accepting P1.A.2 for controlled adoption. Recommendation **PASS — AWAITING INDEPENDENT CHATGPT REVIEW**. P1.2b and all later milestones remain unauthorized.
- Starting checkpoint a7ad214594d3e38a10ef5dc0685de1e58a59f6b1; recoverable Stage A checkpoint 21bf993011835e2cfb9c5b898b946827c191e9a1. Final integration checkpoint is the commit containing the P1.2a report; exact hash supplied in the completion response. No push/remote created.
- Unified root SQLAlchemy 2.0.58 / FastAPI Users 15.0.5 / official adapter 7.0.0; supporting pins match the tested candidate. Before auth integration all 31 foundation tests, nine actual database cases, mypy/Ruff, migration/runtime checks and real health/readiness passed. No forced resolution or private library patch.
- Alembic 0002_identity applied to existing PostgreSQL 18.7/pgvector 0.8.7. Private identity schema/tables belong to NOLOGIN owner; identity role has CRUD only, business runtime cannot read hashes/session records. Boolean validity helper has a non-owner NOLOGIN role, fixed path, narrow column SELECT and no PUBLIC EXECUTE or final schema CREATE. No tenant tables/RLS.
- Four actual routes: GET csrf, POST login, GET me, POST logout under /api/v1/auth. Argon2id, digest-only tokens, atomic preauth consumption/issuance, invalidation trigger, worker bound two, pools two each, immutable Actor and business transaction validity checks. Guarded interactive local-only dev-user CLI; no automatic account or login frontend.
- Integrated evidence: **104 backend passed; 0 failed; 0 skipped** = original 31 + 57 new application authentication/real PostgreSQL cases + 16 configuration/CI-gate unit cases. Dedicated auth gate executed all 57, original DB gate all nine; both reject skips. Strict mypy 52 sources, Ruff lint/92-file format, five frontend tests, TypeScript/build, lock and docs checks passed. Final source/index/secret checks precede commit.
- Review found and fixed hash-upgrade overwrite of a concurrent password change using a locked current-hash recheck; dedicated real PostgreSQL race test passes. Password-upgrade adapter commit remains isolated from issuance. No unresolved critical test failures.
- Actual direct/proxy readiness and liveness HTTP 200; proxy CSRF 200, anonymous me 401, foreign Origin 403. Read-only main-database role/helper audit passed. Test database/owner-only state removed and catalog absence verified; application users remain zero and both runtimes remain ready.
- Local API/ASGI evidence only. GitHub Actions, browser/TLS/reverse-proxy trust, distributed throttling, deployment recovery and full tenant authorization NOT RUN/NOT IMPLEMENTED. Multi-tab CSRF requires fresh bootstrap and deliberate retry; see authentication documentation. No inference or paid service run.
- Full commands, file/test review targets, resolved failures, limitations and future gates: [P1.2a report](docs/reports/P1.2a-authentication-integration-report.md), [authentication contract](docs/authentication.md), [setup](docs/setup.md). Stop for independent review; proposed P1.2b is not implementation authority.

## Historical P1.A.2 isolated experiment

- P1.1 remains approved. User confirmed P1.A OPTION B and explicitly authorized the isolated SQLAlchemy 2.0.58 continuation. P1.2 remains unauthorized.
- Recommendation **A — ADOPT CANDIDATE FOR REVIEW**, awaiting independent review. This permits no main-application downgrade or production authentication implementation.
- Independent lock/environment: spikes/p1a2/uv.lock and ignored .cache/p1a2/venv; SQLAlchemy 2.0.58, FastAPI Users 15.0.5, official adapter 7.0.0, asyncpg 0.32.0, pwdlib 0.3.0/Argon2 25.1.0 with existing FastAPI/Starlette/Pydantic families. Root manifests/locks/API/configuration and installed SQLAlchemy 2.1.8 remain unchanged.
- Stage A passed before Stage B: restricted real PostgreSQL connection, official adapter CRUD/rollback/cleanup, imports/framework and unchanged synchronous interface. Final isolated suite **57 passed, zero failed/skipped**: 3 compatibility, 42 security/lifecycle, 12 concurrency/credential-race cases, including cancellation after session insertion before commit.
- Proven locally: Argon2id, raw-token absence/digest rejection, expiry/revocation/deactivation, cookie flags, preauth/session CSRF, replay/origin failures, async cleanup/cancellation, immutable handoff and synchronous revocation rechecks. Public credential helper override bounds hashing to two worker threads; a disposable credential-change trigger handles atomic session invalidation. This is not production or tenant/RLS security certification.
- Final diagnostics: seven hash and seven verification samples after one warmup; medians 96.092/95.441 ms. Eight concurrent real-DB login POSTs median 451.478 ms, observed max two password workers; Linux process peak 221.816 MiB. Small-machine ASGI measurements exclude browser/TLS/network overhead; no throughput/resource guarantee.
- Regressions: original environment 31 backend passes including nine real DB cases; same unchanged suite 31 passes in candidate environment; five frontend tests, TypeScript/build passed. Strict typing: 22 foundation sources in both environments, 14 spike sources in candidate; Ruff passed. GitHub Actions and production browser/TLS tests NOT RUN.
- Fixture cleanup passed: catalog confirms zero remaining experiment schema/roles and private state removed; existing runtime readiness passed. No Docker/sudo, host permission/config change, volume reset, provider, paid infrastructure or remote/push.
- Results and complete commands are in the [P1.A.2 report](docs/reports/P1.A.2-authentication-compatibility-report.md), with sanitized evidence under spikes/p1a2/results. Checkpoint hash is supplied in the final response after staged/secret checks.
- Next action: ChatGPT independent review/user decision on candidate and maintenance cost. No automatic root dependency change or P1.2 work.

## Historical P1.A assessment

- User authorization on 2026-11-30 explicitly **APPROVED P1.1** and authorized the bounded P1.A feasibility assessment. P1.2 and later milestones remain unauthorized.
- **P1.A feasibility BLOCKED / NOT PASSED; recommendation OPTION B — REVISE DESIGN.** Official FastAPI Users adapter 7.0.0 requires SQLAlchemy >=2.0,<2.1, incompatible with the approved 2.1.8 foundation. Isolated uv resolution failed, exit 1. Verified wheel metadata/source and recorded provenance. This is a dependency/architecture conflict, not a PostgreSQL or sandbox failure.
- Stopped before executable authentication work, as expressly required by the authorization. No auth packages installed, production routes changed, credentials created, role/schema/table provisioned or migration added. Root manifests/locks and installed foundation remain unchanged.
- Metadata-only proposed control with SQLAlchemy 2.0.58 resolves 38 packages, exit 0. This is not import/runtime/security/session proof. Requires a reviewed P1.A continuation and explicit authorization before implementation. Separate async/sync pools do not permit different installed SQLAlchemy versions in one process.
- All 15 requested authentication security-test groups and the additional Phase 0 cancellation/revocation/measurement cases are NOT RUN, not passed or silently skipped. No authentication test suite was collected. P1.A cannot authorize P1.2.
- Regression recheck: 31 backend cases passed, zero failures/skips, including all nine real PostgreSQL cases; direct restricted-role database readiness passed. Ruff lint/format, strict mypy, five frontend tests, TypeScript and production build passed. GitHub Actions NOT RUN.
- Artifacts: isolated diagnostic requirements/provenance under spikes/p1a and the P1.A report. Local checkpoint follows staged/secret review; hash is supplied in the response. No remote/push or Docker administration.
- Next action: independent review of OPTION B, then explicitly authorize a bounded revised P1.A experiment, or choose another reviewed approach. Do not adopt a SQLAlchemy downgrade, custom adapter or external IdP automatically.

Details: [P1.A authentication feasibility report](docs/reports/P1.A-authentication-feasibility-report.md). Earlier P1.1 results below are historical; the newer user approval supersedes their awaiting-review status.

## P1.1 historical verification record

- Phase 0.1 corrections accepted for progression by the user's P1.1 authorization.
- Authorized scope: **P1.1 only**. Final recommendation **PASS**, awaiting ChatGPT independent review and user acceptance.
- Real database verification: direct TCP through sanctioned host execution reaches PostgreSQL 18.7 and pgvector 0.8.7. Baseline migration applied and idempotently rechecked at 0001_foundation (head). Runtime/migrator identity separation, ownership and restricted privileges passed; a real vector-distance operation succeeded. No Docker daemon access is needed for these tests.
- Final regression checks: 31 backend tests passed, zero failed/skipped, including all nine real database cases; Ruff lint/format, strict mypy on 22 sources, five frontend tests, TypeScript and production build passed. Real backend liveness and direct/proxy readiness return HTTP 200; shell/connectivity checks passed.
- Persistence verified: isolated committed marker survived the user's normal restart of evidoc-postgres-1. PostgreSQL start-time change was independently observed, runtime readiness recovered and all nine DB tests passed again afterward. Probe objects/state were removed; no existing application data or volume was deleted. Codex executed no sudo/Docker operation.
- CI: dedicated integration job forces real DB tests and rejects skips/missing/unsuccessful results; locally executed gate passed nine real cases. Six gate unit cases pass. GitHub Actions execution remains NOT RUN. Five new probe-state unit cases guard cleanup identifiers.
- Both locks, image digest and CI action references remain pinned/unchanged. Tested Python remains 3.13.9 and Node 24.16.0; no current patch/security or production-release claim. Container startup/health were user-reported; PostgreSQL version, extension and actual behavior were independently queried by Codex.
- Local Git works through sanctioned host execution. Previous checkpoint: 462819cd4b38299874e4ee99054b4504a14a38ce. A new final-verification checkpoint follows secret/staged checks; its hash is emitted in the final response. No remote creation/push; personal Git identity omitted.
- No auth, tenant RLS/schema, uploads, workers, retrieval, model download/inference, hosting or paid services introduced. Root AGENTS.md is current. Canonical master prompt remains absent/untouched.
- Next action: ChatGPT independent review and user acceptance of P1.1. P1.A and P1.2 require separate explicit authorization; do not begin automatically.

Details: [final verification report](docs/reports/P1.1-final-verification-report.md), [historical recovery report](docs/reports/P1.1-recovery-report.md), [original engineering report](docs/reports/P1.1-engineering-report.md), [setup](docs/setup.md), [decisions](DECISIONS.md), [approved architecture](docs/phase-0/02-architecture.md).
