# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.1 is approved. P1.A feasibility is BLOCKED pending a design revision.** The official FastAPI Users SQLAlchemy adapter excludes the foundation's SQLAlchemy 2.1.8. The resolver confirms the conflict; a metadata-only 2.0.58 control resolves, with no environment changes. Authentication implementation stopped at this gate. The 31 foundation backend tests, nine included real database cases, five frontend tests and quality/build checks passed again. See the P1.A report for OPTION B and unexecuted security cases.

The foundation contains a FastAPI API with separate liveness/readiness, a React service-status shell, local PostgreSQL/pgvector configuration and an empty Alembic application baseline. No authentication, uploads, retrieval, inference or tenant policies are implemented.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [P1.1 final verification report](docs/reports/P1.1-final-verification-report.md)
- [P1.A authentication feasibility report](docs/reports/P1.A-authentication-feasibility-report.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: bounded P1.A only, stopped at its incompatibility gate for independent review. Revised implementation and P1.2 require explicit authorization. No public deployment or remote publication is authorized.
