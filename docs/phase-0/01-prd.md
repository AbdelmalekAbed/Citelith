# Evidoc — Product requirements

P2.2a implementation status (2026-12-11): the user approved P2.1 for local development and authorized deterministic TXT/Markdown extraction/provenance/derived lifecycle only. Existing private immutable originals remain. Migration0005 adds forced-RLS runs and one compact line-indexed source span per run, bounded explicit synchronous processing, atomic publication and immediate parent-bound derived denial plus offline physical redaction. [Canonical extraction/provenance contract](../extraction.md), [Stage A review](../decisions/P2.2a-extraction-plan.md) and [P2.2a report](../reports/P2.2a-text-extraction-report.md) define the reviewed adaptation and actual evidence. Worker/subprocess PDF/DOCX/OCR, chunks, retrieval, embeddings, citations/answers, backup replay and RAG designs below remain future requirements, not completed behavior or authorization. New explicit authorization supersedes historical phase notices.


Status: Phase 0 APPROVED WITH CONDITIONS, as communicated by the user; Phase 0.1 corrections awaiting independent review. Date: 2026-11-13 (Africa/Tunis). Codex is the sole implementation agent; ChatGPT is the independent reviewer.

## Starting state and authority

The working directory `~/Evidoc` contained no project files. Its `.git`, `.agents`, `.codex`, and `.aws` directories were empty environment-managed placeholders; their presence does not establish an initialized repository. No applicable `AGENTS.md` was found in the directory or its ancestors. `docs/MASTER_PROMPT.md` was absent and has not been created or modified. The attached master prompt is the governing request for this specification.

Only the existing ten Markdown specifications may be revised in Phase 0.1. No implementation, dependency installation, Git initialization, model download, cloud provisioning, purchase, or P1.1 work is authorized. Designs and targets below are not implemented behavior or achieved measurements. The user communicated independent review as APPROVED WITH CONDITIONS; correction acceptance and every implementation transition still require explicit authorization.

## Customer and value

Target: a small or medium technical equipment distributor whose support, sales, and operations staff consult manuals, warranty policies, installation procedures, and FAQs. Buyer: operations or support lead. Daily user: employee answering equipment and service questions. Administrator: employee responsible for document currency and workspace access.

Value: reduce manual document lookup while making the evidence and its limitations inspectable. The portfolio should demonstrate retrieval engineering, authorization, reproducible evaluation, and usable workflows. It must not promise that every generated statement is correct.

## Scope and requirements

| ID | Requirement | Delivery |
| --- | --- | --- |
| DOC-01 | Upload text PDFs, TXT, Markdown; retain original bytes and source locations | Phase 2 |
| DOC-02 | Durable processing status, bounded retries, meaningful errors, delete and reprocess | Phase 2 |
| DOC-03 | DOCX with heading/paragraph/table references; no invented pagination | Phase 2 |
| DOC-04 | Workspace-scoped content hash deduplication; explicit replacement/version lineage | Phase 2 |
| RET-01 | Authorized keyword, semantic, and hybrid retrieval with identical corpus filters | Phase 3 |
| RET-02 | English and French embedding support and lexical configuration from the outset | Phases 2–3 |
| QA-01 | Evidence-grounded answers, resolvable citations, missing-evidence abstention | Phase 3 |
| QA-02 | Bounded multi-turn history with fresh retrieval; disclose potential conflicts | Phase 3 |
| UX-01 | Login, library/upload, status, chat, source viewer, logout in a minimal accessible UI | Phases 1–3 |
| UX-02 | Polished responsive navigation, history, management and settings | Phase 4 |
| SEC-01 | Backend membership/role checks and database tenant policies across all data paths | Phase 1 onward |
| SEC-02 | Two fictional organizations, deterministic isolation tests, untrusted file controls | Phases 1–3 |
| OPS-01 | Structured redacted logs, latency, usage, token/cost estimates and enforced limits | Phases 1–3 |
| EVAL-01 | Reviewed corpus: at least 30 questions in Phase 3, at least 80 in Phase 5 | Phases 3, 5 |

MVP means completion through Phase 3, including DOCX, minimal multi-turn chat and explicit version comparison. Phase 4 expands usability, rather than supplying the first usable frontend. General contradiction discovery is not an MVP promise: targeted comparisons must identify uncertainty and cite both versions when supported.

## Non-functional requirements

- Isolation: no foreign workspace content, identifiers, titles, counts, snippets, or citations in responses, prompts, exports, logs exposed to users, or storage downloads. No cross-workspace deduplication signals.
- Evidence integrity: every returned citation resolves to authorized immutable source provenance. A valid reference is necessary but does not prove semantic support.
- Reliability: processing survives API/worker restart; publication is atomic; deletion immediately excludes evidence. Provider failure is an error, not an unsupported-answer diagnosis.
- Reproducibility: Windows 11 via WSL2 Ubuntu, Linux filesystem checkout, Docker Compose, documented migrations and seed data, pinned dependencies and model revisions. No required paid inference.
- Resource/cost limits: [technology budget](03-technology-decisions.md), [RAG limits](06-rag-design.md). All memory and latency figures are planning targets until measured.
- Accessibility: keyboard operation, focus handling, labeled fields, announced upload/chat states, readable contrast; aim for WCAG 2.2 AA on critical workflows, verified with automated checks plus manual review.
- Observability: correlate API request, ingestion job, retrieval run and generation without logging raw documents/questions by default.
- Initial scale envelope: two demo workspaces, up to 100 active documents and 20,000 chunks per workspace; one ingestion and one generation at a time. This is a test envelope, not a capacity claim.

## Demo specification

Create original, explicitly fictional data in a later authorized phase: **Aster Technical Distribution** and **Boreal Equipment Services** (working names, no brand clearance implied). Aster sells an AT-200 pump and AT-50 controller. Plan 10–14 short documents across both companies: manuals, installation SOP, FAQ, two dated warranty versions, returns policy and Boreal-only service terms. Include a small French/mixed-language subset and distinct secret-like canary facts for isolation tests. Originals and rendered formats need stable IDs, hashes, dates, review and licensing metadata.

The demo script must show: a warranty answer; installation/service answer across sources; conflicting warranty versions; an unsupported question; denied cross-organization access; and an updated policy replacing prior active retrieval while historical references remain explicit.

## Explicit exclusions

OCR/scanned-PDF recovery, XLSX, SSO/SCIM, per-document ACLs, autonomous tools/agents, public self-registration, billing, external connectors, arbitrary web browsing, bulk corpus export, mobile app, multilingual UI, high availability and compliance certification. OCR and more extensive multilingual quality work may enter Phase 6 only after approval. Documents with unusable extraction must fail clearly, not silently become empty knowledge.

The minimum credible portfolio stopping point is all Phase 1–3 milestones plus the small documentation/demo packaging milestone in [the backlog](09-milestone-backlog.md). A commercial deployment additionally requires the relevant hardening and operational review.

## Delivery boundaries after independent review (CR-04/CR-05)

P1.1 remains a small runnable foundation: health/API shell, frontend shell, Compose database, locks, empty migration baseline, initial CI and future root `AGENTS.md`. Authentication is evaluated in a separate bounded P1.A feasibility milestone before P1.2. No worker, parser, embedding model, RAG framework, production hosting or full tenant schema belongs in P1.1. P1.3 introduces only mocked inference interfaces, logging and configuration; atomic usage reservations arrive with the first real inference in P3.2. Queue/cleanup functions arrive with document processing in Phase 2.

Every milestone has one demonstrable outcome and its own validation gate; do not introduce later tables/services merely to match the full conceptual model. Keep login/workspace selection in P1.2, upload/status in P2.1, source inspection in Phase 2, and question/cited-answer/abstention in P3.2. Complete the integrated two-organization demo and 30-question evidence report in P3.3 before polishing dashboards. The complete intended product and phase approval checkpoints remain intact.
