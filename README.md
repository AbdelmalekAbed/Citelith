# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P2.2a deterministic text extraction: PASS recommended, awaiting independent review.** The user approved P2.1 for local development. Workspace members retain private TXT/Markdown originals; Owners/Admins can intentionally extract exact immutable versions. Canonical Unicode text and compact original-byte/line provenance publish atomically under forced RLS. A bounded inert preview preserves source markup; deletion immediately denies derived access and manual maintenance redacts it.

349 backend tests (268 real PostgreSQL),84 frontend and17 actual Chrome journeys pass without skips; all approved270/70/14 baseline cases are preserved. Existing session/CSRF/explicit-retry rules remain. No PDF/DOCX/OCR, workers, chunks, retrieval, embeddings, inference/RAG, public deployment or production cleanup/backup guarantee.

- [Canonical text, provenance and derived lifecycle](docs/extraction.md)
- [P2.2a implementation report](docs/reports/P2.2a-text-extraction-report.md)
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

Current authorization: P2.2a only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
