# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P2.1 secure document foundation: PASS recommended, awaiting independent review.** P1.3b was approved for local development. Workspace members can read private TXT/Markdown originals; Owner/Admin can upload and logically delete. Stored originals have immutable version identity, strict UTF-8/size validation, checksums, private local storage and document-specific forced RLS.

The existing session/CSRF model is retained. DB/file publication and offline recovery are explicit separate steps; deletion denies immediately and queues manual physical cleanup. 270 backend tests (214 real PostgreSQL),70 frontend and14 actual Chrome journeys pass without skips, preserving all original179/51/10. No extraction, embeddings, inference/RAG, public deployment or production cleanup/backup guarantee.

- [Private document API, storage and recovery](docs/documents.md)
- [P2.1 implementation report](docs/reports/P2.1-secure-document-foundation-report.md)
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

Current authorization: P2.1 only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
