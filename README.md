# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.3a tenant foundation: PASS recommended, awaiting independent review.** P1.2b was approved for local development. The backend now provides atomic workspace/owner creation and authorized discovery/detail with forced PostgreSQL RLS. All 179 backend tests (134 real PostgreSQL), unchanged28 frontend tests and six Chrome auth journeys passed without skips. Documents, RAG and deployment have not started.

The existing login/session/logout UI is preserved. Tenant functionality is API-only, with restricted runtime permissions, transaction-local context, narrow read helpers, idempotency and explicit pool cleanup. No full workspace administration or future document-isolation claim. Local evidence does not establish production/TLS security.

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
- [P1.3a tenant isolation report](docs/reports/P1.3a-tenant-isolation-report.md)
- [Workspace API and tenant security](docs/tenant-isolation.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.3a only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
