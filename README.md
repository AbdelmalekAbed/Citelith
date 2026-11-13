# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.1 final verification recommends PASS, awaiting independent review.** Real PostgreSQL 18.7/pgvector 0.8.7, Alembic head, restricted roles and restart persistence passed. All 31 backend tests passed with zero skips, including all nine real database cases; five frontend tests and Python/TypeScript/build checks passed. Actual liveness and direct/proxy readiness return HTTP 200. This verifies the local foundation; no subsequent milestone is authorized.

The foundation contains a FastAPI API with separate liveness/readiness, a React service-status shell, local PostgreSQL/pgvector configuration and an empty Alembic application baseline. No authentication, uploads, retrieval, inference or tenant policies are implemented.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [P1.1 final verification report](docs/reports/P1.1-final-verification-report.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.1 only. P1.A and P1.2 require independent review and explicit user approval. No public deployment or remote publication is authorized.
