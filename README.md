# Evidoc

**V1 · Evidence discovery.** Search your workspace by meaning and compare exact excerpts with links to the authorized source preview. The interface shows retrieved passages only. Experimental generative RAG remains disabled. Generated QA would require separate V2 approval. [Use evidence discovery](docs/retrieval.md#evidence-discovery) · [Local database prerequisite](docs/setup.md#advancing-a-local-main-database-from-0008) · [Engineering report](docs/reports/P3.1-E-evidence-discovery-report.md)

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P3.2-E development benchmark.** [Methods and review package](evals/p3_2_e/README.md) · [Development findings](docs/reports/P3.2-E-retrieval-evaluation-report.md). The benchmark documents cross-language retrieval failures. Held-out execution awaits independent annotation review and authorization.

**P2.3b.2 local passage retrieval.** The workspace offers Lexical, Semantic and Hybrid search with exact source previews and indexing coverage. Lexical is the default. The [approved v2 comparison](docs/reports/P2.3b.2-final-evaluation-report.md) is complete. [Search contract](docs/retrieval.md) · [Comparative evidence](evals/p2_3b_2/comparative/README.md)

**P2.3b.1 durable local embeddings.** After indexing a document, an Owner or Admin can queue embedding generation, track real progress and cancel work. A separately started CPU worker publishes complete vectors tied to their original passages. [Worker setup and operation](docs/embedding-worker.md) · [Implementation report](docs/reports/P2.3b.1-durable-worker-report.md)

**P2.3a deterministic chunks and lexical search.** P2.2b was approved locally. Owners/Admins can intentionally index eligible immutable TXT/Markdown/PDF/DOCX extraction results. Members can search actual ranked passages within their selected workspace, inspect exact source locations and open the existing preview. Deletion immediately closes derived access. This native PostgreSQL FTS baseline has no generated answers or semantic retrieval.

- [Chunking, lexical API and deletion contract](docs/indexing.md)
- [P2.3a report and limitations](docs/reports/P2.3a-chunking-lexical-report.md)
- [Frozen fictional retrieval evaluation](evals/p2_3a/README.md)

- [PDF/DOCX formats, provenance and isolation](docs/binary-sources.md)
- [P2.2b verification report](docs/reports/P2.2b-secure-pdf-docx-report.md)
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

Current authorization: P2.2b only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.
