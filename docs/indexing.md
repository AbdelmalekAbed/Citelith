# Deterministic chunks and workspace lexical search

## P2.3b.1 embedding extension

The optional local worker adds private vectors for complete lexical indexes. Exact lexical identities and offsets bind each embedding subwindow. The [worker contract](embedding-worker.md) covers durable processing, authorization, PDF and text provenance by parent reference, and deletion before lexical payload purge. The lexical search endpoint has no dependency on the worker.

## P2.3b feasibility status

The source-bound lexical profile below is the serving contract. The separate [CPU feasibility report](reports/P2.3b-semantic-hybrid-report.md) records the synchronous processing blocker. The P2.3a study is frozen as exposed regression evidence. Model representations and their proposed deletion dependencies require a reviewed processing decision before implementation.

P2.3a is a local lexical baseline authorized after P2.2b approval. It adds no embeddings, semantic/vector/hybrid retrieval, model reranking, generated answers, workers or additional formats. Phase 0's BM25 and model-token chunking requirements remain future work: PostgreSQL `ts_rank_cd` is not BM25. Stable chunk identities are independent of any future model representation.

## Source and exact provenance

Indexing reads an eligible immutable successful extraction, never reparses an original. The [extraction](extraction.md) and [binary-source](binary-sources.md) contracts remain authoritative. Canonical offsets are zero-based Unicode code points, end exclusive. They are neither UTF-8 byte positions nor model tokens. Published text is the exact `canonical[start:end]`, without rewriting or normalization. Repeated text at different positions has different ordinal/identity. White space at the ends of a passage is left out of its range.

Each chunk stores source/workspace/document/version/extraction/generation/span/index identities, ordinal, exact offsets and text SHA256. Chunk UUID is UUID5(index-run UUID, decimal ordinal). A successful run stores the canonical input hash and SHA256 of comma-joined ordered chunk hashes. Chunks and generated English FTS vectors publish in one final transaction.

## Passages

The production profile is `evidoc-lexical/2.1.0`, config SHA256 `7500108b29e3f1e3ceda37fb96dcebbde747f0824bc9b45453d22efd6d2f6b5a`. A passage consists of whole sentences. The rules are in [passages.py](../backend/src/evidoc/indexing/passages.py):

- Blank lines, headings, list items, table rows, and Word paragraphs and cells separate blocks. In PDF text and hard-wrapped notes, a line break inside a sentence does not. A sentence can also cross a PDF page.
- A long block is divided between sentences, into parts of about 400 characters. Abbreviations, initials, decimals and numbering do not end a sentence.
- A heading stays with the text it introduces. In text without markup, such as a CV saved as PDF, a short line without a final mark is read as a heading when it stands directly above a list, when it is one word alone among longer lines, or when much longer text follows.
- Text shorter than 150 characters, such as "English version below" or a line of tags, joins a neighbour when they fit together.
- A passage has at most 1,000 characters. Only a sentence longer than that is divided, at a line break, semicolon, comma or space where possible.
- Passages do not overlap. Only the white space between them belongs to no passage.
- A document has at most 2,100 passages. When 400 characters would give more, the document uses 600, then 900, then passages as full as possible.

When a layout is ambiguous, for example a PDF without blank lines, two paragraphs can stay together. These layouts are not handled specially:

- **Several columns in a PDF:** the text is read in the order the PDF gives. Lines of two columns can be mixed.
- **Repeated headers and footers:** they are ordinary text and can end up inside a passage.
- **Financial tables and equations:** a PDF table has no cells, so numbers can be separated from their labels.
- **Numbered legal clauses:** `1.` and `a)` start a new block, but `1.2` and `Article 5` do not. Clauses can stay together, and a short one can be joined to its neighbour.
- **Short headings in a CV:** they are recognised by position and length, so an unusual one can stay with the text above it.
- **Abbreviations:** the rules know common French and English ones. A missing one can end a passage early.

The size was chosen on the development questions. [Evaluation](../evals/step2_passages/README.md). Profile 2.0.0 had the same rules but left some of those short headings at the end of the previous passage. Profile 1.0.0 used fixed windows of 1,000 characters with an overlap of 150, which could start or end in the middle of a sentence. The `windows` function in [chunking.py](../backend/src/evidoc/indexing/chunking.py) remains for comparisons.

## Changing the index profile

A stored index belongs to one profile. Search, embedding and index status use only the current one, so documents indexed before a change need a new index:

- The index status returns `"outdated": true`. The library shows **Needs re-indexing** and, for an Owner or Admin, a **Re-index** button for all loaded documents. It also requests their embeddings. The server gives 30 CSRF tokens per minute, so after ten requests the button sends one every three seconds. The browser stops waiting for an answer after eight seconds, and a document near the limits can take longer. The button then reads the index status until the server has finished, before it goes on or reports a failure. Its message changes when Semantic search is ready.
- Until then, search leaves these documents out. The originals and the extracted text do not change, so nothing is uploaded or extracted again.
- When the new index succeeds, the same transaction deletes the earlier one with its passages, embedding job and vectors. If it fails, the earlier index stays stored.
- The runtime role can insert only the current profile and cannot delete an index.

To introduce a profile:

1. Change `POLICY` and `VERSION` in [profile.py](../backend/src/evidoc/indexing/profile.py). `CONFIG` follows from `POLICY`.
2. Add a migration modelled on [0013](../backend/migrations/versions/0013_passage_headings.py). Add the new pair to `index_runs_profile_check`, and put the new SHA in the policies `index_current_profile` and `cleanup_replaced`. A change to the text search configuration also needs a new generated `lexemes` column.
3. Update `SCHEMA_REVISION` in [database.py](../backend/src/evidoc/persistence/database.py) and the revision names in the tests and guides.
4. Test on the disposable database, compare retrieval before and after, then follow the [upgrade procedure](setup.md#upgrading-to-0013-passages).

A downgrade is refused once a document has been indexed again, because its earlier index no longer exists.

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

Search is a read-only POST so confidential queries stay out of URLs/access logs. Unknown fields, malformed JSON and invalid lengths/types are rejected. Query maximum256 code points,32 lexical words; actual PostgreSQL parsed-query node count≤63. No control characters. Top-k1–10, default5; request body≤4096 bytes/read3s, SQL statement1s. Empty string gives422; whitespace-only, stop-word-only and punctuation-only queries, and queries whose lexemes are all absent, yield an empty result. Under profile v2 (P3.3b), a query with at least one present lexeme can return partial matches. Error responses disclose no SQL, object names, paths or credentials. Timeout gives generic503; indexing capacity gives429. No user search history is persisted. Query/source text is absent from application logs, analytics, browser storage and URL fragments.

Query profile v2 `english-coverage-ts_rank_cd32` (P3.3b, version2.0.0) uses explicit `pg_catalog.english`. PostgreSQL normalizes the bound query once. Chunks whose stored vector satisfies the AND-semantics `plainto_tsquery` keep the exact v1 order and v1 `ts_rank_cd(...,32)` scores, and they come first. Chunks matching any other distinct query lexeme follow. These partial matches rank by the number of distinct matched lexemes, then by `ts_rank_cd(...,32)` against the any-lexeme query, then by the same stable identifiers. Each lexeme becomes a literal tsquery operand with quotes and backslashes doubled. Raw query text is only ever a bound parameter. A partial match's score is not comparable with a strict score. The v1 profile `english-plain-ts_rank_cd32` (AND only) is reproducible at checkpoint `3da7068`. P3.3b did not change the stored index identity, so it needed no reindex. The policy bytes still name the v1 query terms historically. The P3.3b report records the development-only comparison and query plans. Quotes, `OR`, minus signs and punctuation have plain grammar behavior, not an advanced search language. Rank is a lexical ordering value, never confidence, probability, answerability or BM25. Ties resolve by document UUID, ordinal and chunk UUID. English stemming/stop words apply to every document; no language inference or accent folding is performed. French exact shared terms may work, French morphology/paraphrases/accent variants and unsupported languages have limited recall. Identifiers are subject to PostgreSQL tokenization. Plain/websearch, rank/rank_cd and simple/English/French/max-three alternatives were compared only in the development experiment.

SQL constrains actual workspace, current session/membership, published index, exact extraction/span/generation and stored active parent **before** rank/limit. No global corpus statistics are returned. Selected documents are locked and current source eligibility is rechecked before response; the tenant transaction also rechecks session/member at exit. The unavoidable boundary after final transaction completion remains. A GIN index on terms and workspace B-tree exist. On the48-chunk fictional corpus PostgreSQL chose the workspace B-tree, including the discouraged-seqscan probe. GIN availability is verified, GIN use/scalability is not established.

Migration `0009_lexical_visibility` changes the runtime chunk read policy to test the set of visible succeeded index IDs in the current workspace. The validated composite foreign key includes the full document, version, extraction, generation and span tuple, so every admitted chunk inherits the exact parent's invoker source guard. The existing insert predicate and other roles' policies remain in force. The ranking query reuses the eligible parent set and gets provenance arrays only for the bounded ranked rows in the same statement snapshot. The existing document locks, current source checks and session/membership revalidation still guard delivery.

Results contain bounded actual chunk text, stable chunk/document/version/extraction/span/index IDs, generation, ordinal, canonical range/hash, safe filename/type, lexical score and derived locators. No fabricated snippet/answer or internal path. No-match is `items: []`.

## UI and source health

The selected workspace offers intentional Index document after successful extraction, read-only status to Members, a plain search field, ordered inert-text results, source coordinates and Inspect source. Inspection reauthorizes the original descriptor and opens the existing preview at the chunk's start. SessionClient still owns cookies, CSRF and locks. Ambiguous indexing retains only scoped UUID intent in the fragment, uses GET after refresh and requires explicit same-key retry. Query text/results stay in component memory. Known logout, workspace/account/source deletion or authorization loss conceal results and discard stale responses. A new search requires an intentional submit. Native input maxlength256 is a conservative UTF-16 UI limit; the server enforces256 code points.

Search uses **committed** database source-health state, not an instantaneous filesystem oracle. A missing/corrupt original remains eligible until an existing authorized verification/offline reconciliation commits its fault; preview verifies actual original integrity independently. Once committed missing/deleted, index status, search and raw runtime SQL deny the derived payload. No pending attempt can resurrect it.

## Deletion, recovery and bounds

Parent logical deletion immediately closes chunk/vector reads via FORCE RLS. Existing offline `scripts/reconcile_documents.py` now redacts chunks before spans/original purge: text, generated lexemes, hashes and offsets become NULL, generated payload becomes0, run input/output hashes/count/error/token are redacted. Only opaque IDs/profile/lifecycle tombstones remain. Existing idempotency fingerprints derive solely from scoped opaque IDs/profile, never source text; minimum24h retention and bounded offline expiry apply. Cleanup uses ID/numeric visibility and can operate after session/member revocation. Missing-source and repeated cleanup preserve unrelated documents. Interrupted live attempts older than60s become failed/interrupted. This is a bounded offline operator command, not a scheduler. The manual24h purge target and future backup-deletion journal remain outstanding. Logical redaction is not immediate physical erasure from old pages, GIN entries, WAL, backups or SSD media.

Maximum256 nonpurged index runs globally;64MiB logical indexed payload computed as UTF-8 body bytes + UTF-8 textual vector representation +128 bytes/chunk. This includes overlap/lexeme amplification, but **not** all heap/TOAST/GIN/B-tree/WAL/disk overhead. Capacity checks serialize with a numeric global advisory lock; max2100 chunks/run and1000 code points/4000 bytes/chunk. Local root flock allows one document/extraction/index/reconcile writer at a time. Computation has cooperative10s deadline/cancellation checks and existing bounded SQL/pool waits. The near-limit test and actual PostgreSQL relation sizes are observations, not throughput or production sizing guarantees. See [P2.3a report](reports/P2.3a-chunking-lexical-report.md).

## Reproduction and limits

Use the [setup guide](setup.md) and recorded disposable database only for testing. Run `scripts/check_index_integration.py` for 74 exact reviewed real PostgreSQL cases; missing/substituted/duplicated/skipped/failed/error/malformed evidence fails the gate. The8 gate XML unit cases are synthetic and separate from real integration. CI includes the same dedicated gate; remote GitHub Actions is NOT RUN locally. Frozen corpus/labels/profile/results and reproduction commands are in the [evaluation directory](../evals/p2_3a/README.md).

The fictional family-held-out sample has16 answerable and4 no-answer cases. Scores0.75 expose lexical vocabulary mismatch; they establish neither production quality nor answerability. Codex authored the independent source-range labels, which have not received independent human review. No tuning on held-out results. Python3.13.9/Expat2.6.3 patch review remains an explicit public-deployment blocker. Public deployment and all model retrieval/generation remain unauthorized.
