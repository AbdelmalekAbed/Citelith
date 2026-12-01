# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.1 is approved. P1.A.2 recommends adopting the isolated candidate for review.** The authorized SQLAlchemy 2.0.58 experiment passed 57 compatibility/security/concurrency tests with real PostgreSQL and zero skips. The foundation remains on 2.1.8; its 31 backend tests passed in both environments, plus five frontend tests and quality/build checks. Disposable fixtures were removed. Experimental authentication is not mounted on the application, and P1.2 is not authorized.

The foundation contains a FastAPI API with separate liveness/readiness, a React service-status shell, local PostgreSQL/pgvector configuration and an empty Alembic application baseline. No authentication, uploads, retrieval, inference or tenant policies are implemented.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [P1.1 final verification report](docs/reports/P1.1-final-verification-report.md)
- [P1.A authentication feasibility report](docs/reports/P1.A-authentication-feasibility-report.md)
- [P1.A.2 authentication compatibility report](docs/reports/P1.A.2-authentication-compatibility-report.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: isolated P1.A.2 only, awaiting independent review. Main-application adoption and P1.2 require explicit authorization. No public deployment or remote publication is authorized.
