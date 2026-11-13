# Evidoc project state

Date: 2026-11-13 (Africa/Tunis). Codex is the sole implementation agent.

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
