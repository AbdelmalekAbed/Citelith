# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.3b workspace frontend: PASS recommended, awaiting independent review.** P1.3a was approved for local development. Users can now create, select and switch authorized workspaces with safe refresh/recovery. All179 backend tests,51 frontend cases and10 actual Chrome journeys passed without skips. No documents, inference/RAG, full membership administration or deployment.

The existing cookie/session/CSRF model and forced PostgreSQL RLS are preserved. Workspace names/roles are fresh server data; UUID preferences never establish permission. Ambiguous creation reuses the original key. This is local evidence, not production/TLS or future document-isolation certification.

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
- [P1.3b workspace frontend report](docs/reports/P1.3b-workspace-frontend-report.md)
- [Workspace frontend and browser checks](docs/workspace-frontend.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.3b only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
