# Evidoc project state

Date: 2026-11-30 (Africa/Tunis). Codex is the sole implementation agent.

## Current milestone — P1.A assessment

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
