# Evidoc project state

Date: 2026-11-13 (Africa/Tunis). Codex is the sole implementation agent.

- Phase 0.1 corrections accepted for progression by the user's P1.1 authorization.
- Authorized scope: **P1.1 only**. Source artifacts implemented; acceptance **BLOCKED / NOT PASSED**.
- Recovery passing checks: 17 backend tests, strict mypy on 21 sources, Ruff lint/format; frontend TypeScript, five tests, production build and live shell HTTP 200. Real API/proxy checks returned liveness 200 and dependency-unready 503. Shell/Compose/document/security checks passed. Earlier locked installs remain recorded in the engineering report.
- Unverified critical checks: real Postgres/pgvector/migration/runtime privileges and database restart/persistence; nine integration tests remain explicitly skipped. Host Docker is active, but socket root:docker 0660 excludes current user USER (not a docker-group member). Native Ubuntu, not WSL. Both sandbox and sanctioned host Docker connectivity fail. User/admin action and a refreshed session are required before database verification.
- Recovery correction: separate CI integration job runs a fail-closed gate requiring all nine real database tests, zero skips. Six new tests validate the gate, not PostgreSQL. Existing ownership test now also checks application-schema ownership and effective CREATE privileges.
- Both locks, database image digest and CI action commit references are verified/pinned. CI is authored but not run remotely; no acceptance without remaining real database checks. Tested Python was 3.13.9 (initial uv catalogue), current isolated uv is 0.13.8; patch refresh remains part of clean-environment verification. Do not call the tree a verified release.
- Original Git initialization failed on a sandbox-only read-only `.git` placeholder. Sanctioned host diagnostics found no actual Git directory and normal owner write permissions. Normal host-side initialization succeeded; a local checkpoint is created after secret/staging checks, with its hash reported in the recovery response. No remote creation/push. Personal Git identity is omitted from reports.
- No auth, tenant RLS/schema, uploads, workers, retrieval, model download/inference, hosting or paid services introduced. Root AGENTS.md is current. Canonical master prompt remains absent/untouched.
- Next action: complete the blocked P1.1 verification in a suitable environment and obtain independent review/user approval. P1.A is a proposal only and must not begin automatically.

Details: [recovery report](docs/reports/P1.1-recovery-report.md), [original engineering report](docs/reports/P1.1-engineering-report.md), [setup](docs/setup.md), [decisions](DECISIONS.md), [approved architecture](docs/phase-0/02-architecture.md).
