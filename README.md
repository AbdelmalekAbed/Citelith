# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.1 source implementation is prepared, but acceptance is BLOCKED.** Recovery checks passed: 17 backend tests, mypy/Ruff, five frontend tests, type/build checks and real API/proxy startup. Nine database tests remain skipped: the running host Docker daemon denies socket access to the current user. Migration, privileges, persistence and readiness HTTP 200 remain unverified. A dedicated CI job now rejects skipped database tests. Git works through sanctioned host execution. See the recovery report before treating this as a verified release.

The foundation contains a FastAPI API with separate liveness/readiness, a React service-status shell, local PostgreSQL/pgvector configuration and an empty Alembic application baseline. No authentication, uploads, retrieval, inference or tenant policies are implemented.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.1 only. P1.A and P1.2 require independent review and explicit user approval. No public deployment or remote publication is authorized.
