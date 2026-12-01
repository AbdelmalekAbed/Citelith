# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.2b authentication frontend: PASS recommended, awaiting independent review.** P1.2a was approved for local development. The application now has login, session restoration, logout and safe cross-tab/recovery behavior. All 108 backend tests, 28 frontend unit/component tests and six actual Chrome journeys passed without skips. P1.2b is the only authorized increment; tenant/RAG and deployment have not started.

The local application uses reviewed PostgreSQL/pgvector and separate restricted identity/business persistence. Browser credentials remain HttpOnly cookies; CSRF stays in memory. No public registration, full dashboard, workspace policies, documents or inference. Local browser evidence does not establish production/TLS security.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [P1.1 final verification report](docs/reports/P1.1-final-verification-report.md)
- [P1.A authentication feasibility report](docs/reports/P1.A-authentication-feasibility-report.md)
- [P1.A.2 authentication compatibility report](docs/reports/P1.A.2-authentication-compatibility-report.md)
- [P1.2a authentication integration report](docs/reports/P1.2a-authentication-integration-report.md)
- [Authentication API and security boundaries](docs/authentication.md)
- [P1.2b frontend authentication report](docs/reports/P1.2b-frontend-authentication-report.md)
- [Frontend and browser verification](docs/frontend-authentication.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.2b only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
