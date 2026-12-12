# Deterministic chunks and workspace lexical search

## P2.3b.1 embedding extension

The optional local worker adds private vectors for complete lexical indexes. Exact lexical identities and offsets bind each embedding subwindow. The [worker contract](embedding-worker.md) covers durable processing, authorization, PDF and text provenance by parent reference, and deletion before lexical payload purge. The lexical search endpoint has no dependency on the worker.

## P2.3b feasibility status

The source-bound lexical profile below is the serving contract. The separate [CPU feasibility report](reports/P2.3b-semantic-hybrid-report.md) records the synchronous processing blocker. The P2.3a study is frozen as exposed regression evidence. Model representations and their proposed deletion dependencies require a reviewed processing decision before implementation.

P2.3a is a local lexical baseline authorized after P2.2b approval. It adds no embeddings, semantic/vector/hybrid retrieval, model reranking, generated answers, workers or additional formats. Phase 0's BM25 and model-token chunking requirements remain future work: PostgreSQL `ts_rank_cd` is not BM25. Stable chunk identities are independent of any future model representation.

## Source and exact provenance

Indexing reads an eligible immutable successful extraction, never reparses an original. The [extraction](extraction.md) and [binary-source](binary-sources.md) contracts remain authoritative. Canonical offsets are zero-based Unicode code points, end exclusive. They are neither UTF-8 byte positions nor model tokens. Published text is the exact `canonical[start:end]`, without trimming, rewriting or normalization. Repeated text at different positions has different ordinal/identity. Whitespace-only windows are omitted.

The frozen production profile is `evidoc-lexical/1.0.0`: fixed windows of at most 1000 code points, overlap150, advance850; at most1536 chunks from the existing1048576-code-point extraction bound. Config SHA256 is `715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9`. Each chunk stores source/workspace/document/version/extraction/generation/span/index identities, ordinal, exact offsets and text SHA256. Chunk UUID is UUID5(index-run UUID, decimal ordinal). A successful run stores the canonical input hash and SHA256 of comma-joined ordered chunk hashes. Chunks and generated English FTS vectors publish in one final transaction.

The comparison-only source strategy prefers existing source boundaries in the last200 code points of a proposed window, then paragraph/sentence/line/space boundaries, and always advances. Both strategies were compared on development families. Fixed windows won the documented tie-break because source boundaries gave no measured retrieval gain. The fixed strategy can cross paragraphs/pages/cells; all overlapping source locations are returned in original order. These character defaults are provisional, not proven optimal. Comparison configurations are absent from the production publication path.

Locators are derived from the immutable span rather than copied into chunk rows. Each location includes complete source coordinates and exact clipped canonical intersection. TXT/Markdown return line number and original **complete-line** byte start/end; clipping a chunk never invents byte-exact fragment ranges. PDF returns physical page number, without bounding boxes. DOCX returns actual paragraph/heading or table/row/cell/paragraph coordinates, without page numbers. A1000-character window bounds intersecting source locations; response validation caps1024 per hit. See [frozen evaluation](../evals/p2_3a/README.md) for independent canonical source expectations.

## Persistence, authorization and publication

Additive migration `0007_lexical_index` adds only `index_runs` and `chunks`, the source-span composite parent key and `index` operation kind. Both tables ENABLE/FORCE RLS. Composite keys bind workspace/document/version/extraction/source generation/span and index. Profile constraints, immutable lifecycle triggers, generated `tsvector`, generated logical accounting and deferred completion checks guard exact text/hash/count/ordinal publication. Success is unique per immutable span/config. There are no model/provider/conversation tables.

Trusted Actor UUID/session/workspace context comes from the existing identity boundary. Active Members read/search; Owner/Admin publish. Runtime is a non-owner without SUPERUSER, CREATEDB, CREATEROLE, BYPASSRLS, DDL, DELETE/TRUNCATE or privileged SET ROLE. Fixed-path helpers have reviewed ownership/ACLs and no PUBLIC execution. The numeric-only capacity helper belongs to the existing non-owner NOLOGIN cleanup role; runtime cannot execute it directly or assume that role. Cleanup cannot SELECT chunk text, lexemes, hashes or offsets. Existing arbitrary trusted-runtime SQL/GUC impersonation limits remain: RLS does not protect against arbitrary SQL that can forge a known valid Actor/session pair.

An explicit request binds actor/workspace/key to document/version/extraction/profile even when reusing an existing successful index. Root storage flock serializes local document/extraction/index/maintenance writers; a second contender fails without duplicate publication. Durable claim commits before bounded CPU work. Final publication takes the document advisory lock and rechecks current session, membership, write role, source eligibility/generation/hash, span and attempt token. Complete chunks and success commit together. Read policies hide chunks of running/failed runs. Max3 explicit attempts,60-second stale recovery, fresh attempt token and same run identity; no automatic background replay. Cancellation, rollback and process interruption leave no partial searchable index. Revoked actors may not record failure; offline recovery handles stale running attempts.

## API and query grammar

Routes are under `/api/v1/workspaces/{workspace}`:

| Method/path | Behavior |
| --- | --- |
| GET `/documents/{document}/versions/{version}/index` | Authorized eligible status/profile metadata;409 if extraction not successful |
| POST same path | Owner/Admin, empty body, UUID `Idempotency-Key`, existing CSRF/origin/session guards;201 publication,200 successful reuse |
| POST `/search` | Member read with existing CSRF/origin/session guards, JSON `{ "query": "pump inspection", "limit": 5 }` |

Search is a read-only POST so confidential queries stay out of URLs/access logs. Unknown fields, malformed JSON and invalid lengths/types are rejected. Query maximum256 code points,32 lexical words; actual PostgreSQL parsed-query node count≤63. No control characters. Top-k1–10, default5; request body≤4096 bytes/read3s, SQL statement1s. Empty string gives422; whitespace-only, stop-word-only, punctuation-only and absent terms yield an empty result. Error responses disclose no SQL, object names, paths or credentials. Timeout gives generic503; indexing capacity gives429. No user search history is persisted. Query/source text is absent from application logs, analytics, browser storage and URL fragments.

Production uses explicit `pg_catalog.english`, parameterized `plainto_tsquery`, AND semantics and `ts_rank_cd(...,32)` normalized lexical score. Quotes, `OR`, minus signs and punctuation have plain grammar behavior, not an advanced search language. Rank is a lexical ordering value, never confidence, probability, answerability or BM25. Ties resolve by document UUID, ordinal and chunk UUID. English stemming/stop words apply to every document; no language inference or accent folding is performed. French exact shared terms may work, French morphology/paraphrases/accent variants and unsupported languages have limited recall. Identifiers are subject to PostgreSQL tokenization. Plain/websearch, rank/rank_cd and simple/English/French/max-three alternatives were compared only in the development experiment.

SQL constrains actual workspace, current session/membership, published index, exact extraction/span/generation and stored active parent **before** rank/limit. No global corpus statistics are returned. Selected documents are locked and current source eligibility is rechecked before response; the tenant transaction also rechecks session/member at exit. The unavoidable boundary after final transaction completion remains. A GIN index on terms and workspace B-tree exist. On the48-chunk fictional corpus PostgreSQL chose the workspace B-tree, including the discouraged-seqscan probe. GIN availability is verified, GIN use/scalability is not established.

Results contain bounded actual chunk text, stable chunk/document/version/extraction/span/index IDs, generation, ordinal, canonical range/hash, safe filename/type, lexical score and derived locators. No fabricated snippet/answer or internal path. No-match is `items: []`.

## UI and source health

The selected workspace offers intentional Index document after successful extraction, read-only status to Members, a plain search field, ordered inert-text results, source coordinates and Inspect source. Inspection reauthorizes the original descriptor and opens the existing preview at the chunk's start. SessionClient still owns cookies, CSRF and locks. Ambiguous indexing retains only scoped UUID intent in the fragment, uses GET after refresh and requires explicit same-key retry. Query text/results stay in component memory. Known logout, workspace/account/source deletion or authorization loss conceal results and discard stale responses. A new search requires an intentional submit. Native input maxlength256 is a conservative UTF-16 UI limit; the server enforces256 code points.

Search uses **committed** database source-health state, not an instantaneous filesystem oracle. A missing/corrupt original remains eligible until an existing authorized verification/offline reconciliation commits its fault; preview verifies actual original integrity independently. Once committed missing/deleted, index status, search and raw runtime SQL deny the derived payload. No pending attempt can resurrect it.

## Deletion, recovery and bounds

Parent logical deletion immediately closes chunk/vector reads via FORCE RLS. Existing offline `scripts/reconcile_documents.py` now redacts chunks before spans/original purge: text, generated lexemes, hashes and offsets become NULL, generated payload becomes0, run input/output hashes/count/error/token are redacted. Only opaque IDs/profile/lifecycle tombstones remain. Existing idempotency fingerprints derive solely from scoped opaque IDs/profile, never source text; minimum24h retention and bounded offline expiry apply. Cleanup uses ID/numeric visibility and can operate after session/member revocation. Missing-source and repeated cleanup preserve unrelated documents. Interrupted live attempts older than60s become failed/interrupted. This is a bounded offline operator command, not a scheduler. The manual24h purge target and future backup-deletion journal remain outstanding. Logical redaction is not immediate physical erasure from old pages, GIN entries, WAL, backups or SSD media.

Maximum256 nonpurged index runs globally;64MiB logical indexed payload computed as UTF-8 body bytes + UTF-8 textual vector representation +128 bytes/chunk. This includes overlap/lexeme amplification, but **not** all heap/TOAST/GIN/B-tree/WAL/disk overhead. Capacity checks serialize with a numeric global advisory lock; max1536 chunks/run and1000 code points/4000 bytes/chunk. Local root flock allows one document/extraction/index/reconcile writer at a time. Computation has cooperative10s deadline/cancellation checks and existing bounded SQL/pool waits. The near-limit test and actual PostgreSQL relation sizes are observations, not throughput or production sizing guarantees. See [P2.3a report](reports/P2.3a-chunking-lexical-report.md).

## Reproduction and limits

Use the [setup guide](setup.md) and recorded disposable database only for testing. Run `scripts/check_index_integration.py` for the66 exact reviewed real PostgreSQL cases; missing/substituted/duplicated/skipped/failed/error/malformed evidence fails the gate. The8 gate XML unit cases are synthetic and separate from real integration. CI includes the same dedicated gate; remote GitHub Actions is NOT RUN locally. Frozen corpus/labels/profile/results and reproduction commands are in the [evaluation directory](../evals/p2_3a/README.md).

The fictional family-held-out sample has16 answerable and4 no-answer cases. Scores0.75 expose lexical vocabulary mismatch; they establish neither production quality nor answerability. Codex authored the independent source-range labels, which have not received independent human review. No tuning on held-out results. Python3.13.9/Expat2.6.3 patch review remains an explicit public-deployment blocker. Public deployment and all model retrieval/generation remain unauthorized.
