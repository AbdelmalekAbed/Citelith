# Evidoc — Proposed data model

## P2.3a implementation note (2026-12-11)

Implemented0007 relations: `index_runs` binds workspace/document/version/extraction/generation/source span with fixed profile/version/config, actor/attempt/token, lifecycle and input/output hashes/count. Unique(workspace,span,config) prevents duplicate success. `chunks` binds the exact composite index parent, stable UUID/ordinal, end-exclusive Unicode range, exact body/hash, generated English tsvector and generated logical payload bytes. Ordinal uniqueness, immutable transitions, deferred completeness, per-chunk/run and aggregate bounds apply. Locators remain in the immutable source span and are derived by intersection, without a duplicated chunk_spans table. Both new relations ENABLE/FORCE RLS and have narrow runtime/cleanup grants. Future chunk_embeddings must reference these stable source-bound chunks; no model-specific representation exists.


The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.


Status: conceptual schema for review, not migration code. Cross-references: [architecture](02-architecture.md), [API](05-api-design.md), [RAG](06-rag-design.md).

## Implemented P2.2a extraction slice

`ingestion_runs`: exact source generation/input hash, fixed extractor/version/configuration, initiated/last-attempt actor, running/succeeded/failed/purged, bounded attempt token and safe error/output checksums/counts. `source_spans`: one complete canonical text plus three bounded integer line-offset arrays, composite workspace/document/version/run/generation FK, published/purged and generated logical payload size. Run profile uniqueness and deferred completeness enforce atomic immutable publication. No chunks/jobs/vectors/citation rows are created. See the current extraction contract for exact grants and byte/code-point units.

## P2.2b binary source locators

Migration0006 adds bounded PDF physical-page and DOCX main-part structural locators to the existing compact span. The same original version, workspace, generation, run and checksum fields bind all source representations. The separate profiles preserve historical text provenance. Parent deletion gates both representations and offline reconciliation redacts the binary coordinates. See the [binary source contract](../binary-sources.md).

## Entities

All primary IDs are opaque UUIDs; timestamps are UTC `timestamptz`. Tenant entities carry non-null `workspace_id`. Use explicit constraints, UTC dates for counters, and schema migrations. JSON is reserved for bounded metadata/configuration, not ownership relationships.

| Entity | Principal fields and relationships |
| --- | --- |
| `users` | ID, normalized unique email, password hash, active flag, timestamps; global identity, no workspace content |
| `auth_sessions` | Private identity schema: internal UUID, user FK, unique SHA-256 token_hash, CSRF-token digest, issued/expires_at/revoked_at; raw bearer never stored; custom limited Strategy, not stock raw-token adapter |
| `preauth_sessions` | Private identity schema: hashed anonymous handle, CSRF-token digest, created/expires_at (10 minutes), consumed flag; no user/workspace binding before login; bounded expiry cleanup |
| `workspaces` | ID, name, status, provider policy, configurable daily/token/storage limits |
| `memberships` | Workspace + user unique pair, role `owner/admin/member`, active flag; last-owner guard |
| `documents` | Workspace, title, current version FK, created_by, deletion timestamp; stable logical document |
| `document_versions` | Workspace + document FK, version ordinal, immutable SHA-256, byte size/type, private storage key, original display filename, language, effective dates, supersedes FK, status, active ingestion-run FK |
| `ingestion_runs` | Workspace + version FK, generation number, parser/chunker/profile versions, status, error code, started/finished timestamps; immutable once published |
| `source_spans` | Workspace + ingestion-run FK; ordered extracted text with physical PDF page number, optional printed page label, heading path, paragraph/table coordinates or line interval; location fields nullable by format |
| `chunks` | Workspace + ingestion-run FK, ordinal, text/hash, token count, heading/language, EN/FR/simple full-text vectors |
| `chunk_spans` | Workspace, chunk FK, source-span FK, chunk-text and span-text offset intervals; maps split/overlapping chunks back to extracted provenance |
| `embedding_profiles` | Immutable model ID/revision, dimension, normalization, prefix/tokenizer rules, library version; globally visible configuration, no document content |
| `chunk_embeddings` | Workspace + chunk FK + profile FK unique; initial `vector(384)`; profile and run must match published configuration |
| `jobs` | Workspace, type, target/version/run, status/stage, attempts, available_at, lease owner/expiry, heartbeat, progress counters, safe error code, initiating actor, idempotency key |
| `conversations` | Workspace + creator FK, title, timestamps; private to creator |
| `messages` | Workspace + conversation FK, role, bounded text/structured answer, answer status, parent user message, generation state, retrieval-run FK, unavailable/redacted timestamps; checks apply before body serialization |
| `message_dependencies` | Workspace + generated message FK; every version used in prompt (not only cited sources) and prior generated-message dependency; includes automatic titles/summaries in derived-artifact manifests; transitive deletion checks |
| `retrieval_runs` | Workspace + question-message FK, retrieval config/hash, query language, selected version IDs, durations, ordered evidence manifest; sensitive text excluded from telemetry |
| `citations` | Workspace + assistant-message FK; marker ordinal, version/run/chunk/span FKs, exact offsets, cited claim IDs; source deletion leaves an unavailable tombstone rather than a fabricated link |
| `usage_events` | Workspace, actor, request/provider/model ID, token counts, latency, estimated currency cost, pricing-version, success/error and usage-known flag |
| `daily_usage` | Workspace + UTC day unique; request/token/cost reservations and actual totals; global ceiling uses a separate singleton daily bucket |
| `audit_events` | Workspace, actor, action, target opaque ID, outcome, request ID, timestamp; bounded metadata, no document text |
| `eval_datasets`, `eval_cases` | Dataset version/hash; case ID, family_id, corpus collection ID, workspace/actor fixture, query, category/language, expected behavior and stable gold source spans, split/freeze hash and review metadata |
| `eval_runs`, `eval_results` | Corpus/config/code/model hashes, environment and seed; per-case ranks/answers/citations, metrics, judgments, failures and timings |

Evaluation JSONL/config/result artifacts in Git are the reproducibility source of truth for fictional data. Database evaluation records are optional mirrors for the later dashboard; not all tables need to be introduced in Phase 1. Never check real customer conversations or evaluation traces into Git.

Role grants, schemas and trusted context follow [the database contract](02-architecture.md#database-role-and-context-contract-cr-02). Identity tables are reachable only by the identity role and narrowly projected validity helpers. Own-membership reads are actor/session scoped before workspace selection; membership policy helpers avoid recursive RLS. Use safe NULL-on-invalid context accessors, both USING and WITH CHECK, and real-role tests; custom context settings are not an SQL-injection security boundary. Introduce identity tables in P1.A/P1.2, source/job tables in Phase 2, messages/dependencies/reservations in Phase 3, and optional evaluation/usage dashboards later.

```mermaid
erDiagram
    USERS ||--o{ MEMBERSHIPS : joins
    WORKSPACES ||--o{ MEMBERSHIPS : contains
    WORKSPACES ||--o{ DOCUMENTS : owns
    DOCUMENTS ||--o{ DOCUMENT_VERSIONS : versions
    DOCUMENT_VERSIONS ||--o{ INGESTION_RUNS : processes
    INGESTION_RUNS ||--o{ SOURCE_SPANS : extracts
    INGESTION_RUNS ||--o{ CHUNKS : segments
    CHUNKS ||--o{ CHUNK_SPANS : maps
    SOURCE_SPANS ||--o{ CHUNK_SPANS : locates
    CHUNKS ||--o{ CHUNK_EMBEDDINGS : encodes
    EMBEDDING_PROFILES ||--o{ CHUNK_EMBEDDINGS : defines
    WORKSPACES ||--o{ CONVERSATIONS : contains
    USERS ||--o{ CONVERSATIONS : creates
    CONVERSATIONS ||--o{ MESSAGES : contains
    MESSAGES ||--o{ CITATIONS : cites
    DOCUMENT_VERSIONS ||--o{ CITATIONS : referenced
    EVAL_DATASETS ||--o{ EVAL_CASES : defines
    EVAL_RUNS ||--o{ EVAL_RESULTS : produces
    EVAL_CASES ||--o{ EVAL_RESULTS : evaluated
```

## Enforced invariants and indexes

- Use unique `(workspace_id, id)` parent keys and composite child FKs; matching UUIDs alone cannot connect records across tenants. The document's current-version and version's published-run FKs must also enforce their parent document/version relationship, not only workspace equality.
- Unique `(document_id, ordinal)` and `(version_id, generation)`; one active job per target/generation; deduplicate file hashes within a workspace only. A duplicate returns the authorized existing version; identical bytes under a new logical document require explicit metadata intent rather than an accidental duplicate.
- RLS covers documents, versions, runs, spans, chunks, embeddings, jobs, conversations, messages, citations, usage and audit data. Conversation ownership adds a user predicate. Migration/system configuration tables have separate restrictive grants.
- B-tree indexes begin with workspace and common status/parent fields. GIN indexes serve the three lexical vectors. Start with exact cosine vector search for the demo; add HNSW only after filtered recall/latency measurements justify it.
- `chunk_embeddings` must never mix spaces within a query. A new embedding dimension requires a new typed table/partition migration and full reindex; a new revision of the same dimension still requires a separate profile and reindex. Swap the active profile only after complete indexing.
- Source-span offsets refer to canonical extracted Unicode text, not original PDF byte offsets. Extraction generation and text hashes make references reproducible. PDF page indices are 1-based physical pages; a printed page label is separate display metadata. DOCX has no stable physical pages.
- Gold evaluation evidence uses immutable version hash and source-span identity/offsets, rather than chunk IDs, so chunking comparisons remain meaningful.

## Version and deletion lifecycle

Document versions are immutable. Metadata corrections that change interpretation are recorded and audited. Updating creates a candidate version; only successful ingestion changes `documents.current_version_id`. Ordinary search selects current versions. Explicit comparison can select retained historical versions; neither path includes deleted data.

Reprocessing preserves prior source runs referenced by existing citations; new questions use only the active published run. Historical citation reads resolve the original immutable run and recheck source availability. Retained superseded versions remain readable until explicitly deleted.

## Deletion contract (CR-06)

This is the canonical lifecycle for API, RAG, UI and security specifications. It applies to a document (all versions) or one explicitly deletable retained version.

| Event/state | Required behavior |
| --- | --- |
| Logical deletion commit (`deleted_at = t0`) | Mark target unavailable, increment generation, durably queue cleanup and cancel pending/running target jobs in the same transaction. From t0, no new source bytes, snippets, search evidence, citations or affected generated-answer bodies may be authorized for delivery |
| Generated history after t0 | Check prompt-source manifests and transitive generated-message dependencies at read time, before returning content. Hide the entire affected assistant message, quotes, rendered claims, automatic title/summary and previews immediately; show a generic unavailable marker. Do not wait for purge |
| Multi-source answer loses one source | Hide/redact the entire answer and its excerpts/citations; do not remove only one marker or silently regenerate. Surviving documents and independently supported, unrelated messages remain available. A new user question may create a new answer from current surviving evidence |
| Historical references | Supersession/reprocessing alone retains exact old run/locations, with historical label. Logical deletion overrides historical access: owner of the conversation may receive a content-free 410 tombstone; foreign or unowned requests remain 404. No old quote/title/filename from the deleted source in the tombstone |
| Physical purge | Target completion by t0 + 24 hours: originals/quarantine, extracted spans, chunks/vectors, cached evidence, retrieval payloads, idempotency response bodies, derived answers/quotes/titles/summaries and temporary files. Record completion/failure and alert on overdue work; downtime never relaxes immediate denial or silently moves the deadline |
| After purge | Minimal opaque deletion/audit/citation tombstones may remain without text, filenames, storage keys or embeddings. Source FKs become nullable only in the explicit purge; delete dependent body/dependency rows without deleting unrelated conversations. Independently authored user prompts follow conversation retention, not an automatic guarantee of erasure from someone else's copied text |

Generations use the full prompt-source manifest, including selected but uncited excerpts, and ancestor-message dependencies. Immediately before persistence/delivery verify active membership/session, lifecycle generation and all dependencies in a fresh short transaction. A missing, RLS-hidden, purged or redacted dependency denies content; do not interpret a filtered-away tombstone as proof that no deleted dependency exists. Persisted unavailable/redacted flags remain after dependency payloads are purged. Serialize logical deletion/publication/final answer eligibility against the same target locks or equivalent tested generation guards; never hold those locks across inference. Deletion during provider work cancels best-effort and discards the affected response even if the provider completes. Worker publication and cleanup use valid scoped leases; stale jobs cannot resurrect a tombstone. Cleanup is system work and continues after initiating-user revocation. The cleanup role can redact dependency-identified private messages without exposing them to the ingestion worker.

Race boundary: final response eligibility and a delete are ordered by their database commit/guard. Responses authorized after t0 are denied; bytes delivered or authorized for an already-started download before deletion cannot be recalled. Check every new range request; cancel active generation/download streams best-effort, but do not claim remote browsers/providers erase bytes already received. UI clears affected cached views on deletion/next authorization response; private responses use no-store.

When backups are enabled (planned P5.1), retain at most seven daily copies with a maximum age of seven days, including originals and database snapshots. A deletion journal of opaque IDs/timestamps must survive rollback to an older snapshot. Before acknowledging a deletion in a backed-up deployment, its journal entry must be durably copied outside that snapshot's restore boundary; failure is visible/retryable even though active deletion remains enforced. Use a transactional outbox for journal delivery, never claim an atomic DB/filesystem write. Backups expire rather than being claimed immediately scrubbed. Before reopening a restore, replay the latest journal, apply tombstones/redaction, invalidate restored sessions, finish required purge and verify isolation. If the current journal is unavailable, restore stays offline. This needs a rehearsal, not a promise that restoring old database tombstones alone is sufficient. Before backup support exists, no backed-up/production recovery guarantee is offered.

Required tests: delete before/after publication; delete during inference and leased-job replay; immediate blocked historical/source/range reads; immediate suppression of a mixed-source answer and its descendants while unrelated answers survive; idempotency cache denial; offline worker/overdue purge; interrupted cleanup retry; restore of a snapshot predating deletion using newer journal; unavailable journal blocks startup. Physical deletion tests inspect storage and derived rows, not only API 404s.
