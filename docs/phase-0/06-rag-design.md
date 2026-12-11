# Evidoc — Evidence-first RAG design

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.

Status: proposed pipeline and experimental settings, not measured results. [Evaluation plan](08-evaluation-plan.md) defines how to select the shipping configuration.

## Ingestion and source provenance

1. Stream upload to private quarantine under an application-generated key. Validate size, extension, detected content and parser result. Compute SHA-256 without loading the whole file. Workspace-scoped duplicates reuse an authorized version; replacement creates a new immutable version.
2. Parse in a bounded, network-disabled subprocess. For PDFs preserve 1-based physical page indices and separate printed page labels when available; flag suspiciously sparse extraction and unsupported scanned pages. pypdf is not OCR and cannot recover image-only text. [Extraction limitations](https://pypdf.readthedocs.io/en/stable/user/extract-text.html).
3. For DOCX preserve heading hierarchy, paragraph order, table/row/cell coordinates; include supported headers/footers explicitly or report omissions. Do not claim Word page numbers. Text/Markdown preserve line intervals and heading paths. No external links, macros or embedded objects are executed/fetched. Plain UTF-8 is the initial text encoding; reject invalid encoding with a useful error.
4. Normalize whitespace conservatively; keep immutable extracted source spans and mappings for any normalization. Repeated headers/footers can be tagged, but automated removal cannot destroy provenance. Tables use row-oriented text with column headings; flag merged/complex tables requiring manual review. Extraction errors remain visible in status and answer limitations.
5. Create structure-aware chunks within page/section boundaries where possible: target 240 embedding tokens, maximum 320 including heading text, overlap around 40 only inside the same section. Split long paragraphs/tables with stable span/offset mappings; preserve warning steps and headings. These are starting parameters to compare, not universal optima.
6. Embed in small CPU batches and stage full-text/vector rows under an ingestion run. Validate counts, finite vectors, dimension and source mappings, then publish atomically. Reject empty/partial unusable extraction. Failure retains prior published generation and records a safe error.

## Embedding and multilingual lexical design

Recommend `intfloat/multilingual-e5-small` with immutable repository revision and Sentence Transformers configuration. Use `query: ` and `passage: ` prefixes for every language, normalized vectors and cosine distance. Enforce the model's 512-token input ceiling including prefixes/special tokens and heading metadata; never rely on silent truncation. The model card specifies 384 dimensions and these conventions. [Model card](https://huggingface.co/intfloat/multilingual-e5-small).

Store each chunk's EN, FR and `simple` PostgreSQL search vectors and use GIN indexes. Preserve product codes as searchable tokens and exact normalized metadata. Query both EN and FR configurations from the outset; `simple` provides a fallback for mixed text/product identifiers. Deduplicate candidate IDs; use the maximum within-document lexical score across the three configurations as an initial ranking rule, then measure its bias. Do not silently treat mixed documents as English. Accent normalization requires a versioned text-search configuration and tests; retain original accents in source text. PostgreSQL `ts_rank_cd` is a lexical ranker, not BM25; label the baseline accurately. [Text search controls](https://www.postgresql.org/docs/current/textsearch-controls.html).

Detect/record coarse EN/FR/mixed/unknown language for display and analysis; initial search does not depend on a perfect language classifier. Run French and cross-language probes before locking the embedding profile. Changing model, tokenizer, prefixes or normalization requires re-embedding, even when dimension stays 384. Reindex in parallel staging profiles and swap only when complete.

## Retrieval experiment and production selection

Three required configurations use identical authorized corpus/version filters, chunking and query set:

- **K: keyword baseline** — PostgreSQL full-text ranking plus exact product-code matching; no LLM query expansion.
- **S: semantic baseline** — exact scoped cosine similarity over the active embedding profile; no approximate index initially.
- **H: hybrid candidate** — top 20 K and top 20 S; reciprocal-rank fusion `sum(1 / (60 + rank))`, equal branch weights, unique chunk IDs. The constant and candidate counts are versioned starting settings.

All candidate SQL includes tenant, membership, lifecycle, published-generation and requested version constraints, protected by RLS. Never retrieve global top-k and filter unauthorized results in Python. Exact vector scanning is acceptable for the initial test envelope; HNSW requires measured improvement and tests for filtered recall. pgvector documents that approximate indexing plus filters can produce too few results; iterative scans are a later mitigation, not an authorization mechanism. [pgvector filtering](https://github.com/pgvector/pgvector#filtering).

Select up to six evidence chunks, deduplicate overlap, diversify documents without hiding explicit versions, and optionally add an adjacent authorized span within the same token budget. Persist final evidence order and spans. RRF scores are ranks, not calibrated probabilities. Calibrate evidence sufficiency separately by retrieval mode on reviewed development questions; never apply a universal cosine cutoff or infer correctness from model confidence. If no candidates or no evidence meets the approved gate, return an abstention without a generation call. Report when selected documents are still processing.

Hybrid ships only if evaluation supports it; a simpler baseline may win. Reranking, query rewriting and context expansion are separate Phase 6 experiments unless the Phase 3 review authorizes a narrowly scoped correction.

## Context, conversation and generation

System instruction defines evidence-only answering, explicit uncertainty, citation identifiers, and that retrieved text is untrusted data. Separate user question and delimited evidence blocks; each block carries an ephemeral ID, immutable version ID, title, location and exact excerpt. Disable provider tools, browsing, file search and execution. Do not send original files to the provider; send only selected authorized excerpts.

Prior turns are conversational context, never evidence. Bound recent turns to the history allocation; re-retrieve every question and reauthorize old references. Exclude source-unavailable prior turns and their derived summaries/titles; persist ancestor-message dependencies for any generated history actually used. Use the original question plus a bounded recent user turn for follow-up retrieval initially; ask a clarification when an ambiguous pronoun cannot be resolved. Do not insert prior assistant statements into the evidence set.

Proposed local limits (deployment caps may only be lowered by workspace owners):

| Limit | Initial value |
| --- | --- |
| Total context including reserved generation | 4,096 provider tokens |
| Maximum input | 3,328 tokens |
| Maximum output, including any reasoning tokens | 768 tokens |
| Evidence allocation | At most 2,000 tokens within input limit |
| History allocation | At most 400 tokens within input limit |
| Question | At most 2,000 characters and remaining input allocation |
| System/schema/metadata | Budget exact rendered size; shrink evidence/history first |
| Daily real inference | 50 requests/workspace and 100 globally; UTC reset |
| Concurrency | One generation globally, one per conversation; one parser/embedding batch |
| Generation deadline | 45 seconds provider; 60 seconds total request |

Count the final provider-rendered prompt with the pinned tokenizer or provider token-count endpoint; account for schema/template overhead and enforce a safety allowance if provider framing is uncertain. Fail closed if a reliable upper bound is unavailable. An adapter must enforce output/context limits for its provider, including thinking tokens; non-thinking local mode is the default. Truncation never cuts source identifiers or makes claims look complete. Answer too long/schema-incomplete is a generation failure.

Daily admission atomically reserves a request in workspace and global counters and worst-case tokens before calling the provider. Replay of an idempotency key uses the same reservation. Initially permit one generation attempt per submission: no hidden provider retry or repair calls. Failed/unknown attempts consume the request reservation; usage unknown retains worst-case reservation. Later retries must each reserve budget. No paid fallback or automatic model switch. If paid usage is later approved, add an explicit daily monetary ceiling and versioned prices; estimate `(input_tokens * input_rate + output_tokens * output_rate) / 1,000,000`. Estimates are not invoices. Mock mode is labeled and does not imply real inference quality.

The CPU embedding model is loaded once in the worker; query embedding requests use short-lived prioritized DB jobs with a request deadline. Retrieval waits only within its bounded deadline. Worker absence yields 503, never unannounced lexical-only fallback. This avoids duplicate model RAM while accepting a small measured polling delay. Typed embedding/generator interfaces allow later service separation without requiring it now.

## Answer and citation validation

Generator returns a bounded schema: status, atomic claims with evidence IDs, supported quotations where useful, and limitations. Treat its status as a proposal. Server constructs rendered prose from validated claims and derives titles, page/section links and excerpts from stored provenance. It must reject unknown evidence IDs, foreign/deleted/unpublished chunks, chunks outside the selected current or explicit historical-compare scope, impossible offsets and invented quotes. Retained superseded versions and old source runs remain valid for authorized historical citation reads, as defined in the data model. Every factual claim requires one or more citations; exact source-substring validation does not establish entailment, which needs evaluation.

Before persistence/delivery, recheck current session/membership and every prompt-source lifecycle/generation, plus ancestor-message dependencies, not just sources finally cited. Record a dependency manifest before provider invocation. Synchronize final eligibility with deletion/publication through short tested transactions/guards. Deletion during generation cancels best-effort and discards output; no partial cited answer is returned. An update/reprocess keeps historical provenance readable but invalidates a current-mode in-flight generation whose selected lifecycle generation changed, allowing a safe explicit retry. One invalid citation fails the answer closed with a generation-validation error; do not silently remove references and display an unsupported claim. No blanket model-confidence score is exposed as truth.

The [canonical deletion contract](04-data-model.md#deletion-contract-cr-06) applies to all RAG artifacts: immediate read-time suppression at logical deletion, full multi-source-answer suppression if any dependency is deleted, and physical purge within the proposed 24-hour deadline. Source deletion also invalidates stored idempotency answers, prompt snapshots, previews and generated descendants. Retained historical versions remain citable after supersession/reprocessing, but deletion overrides historical access. Routine citations cannot retrieve original bytes using a stored link alone. A provider may already have received excerpts before deletion; do not claim active-storage purge erases provider-side data or user downloads. Backup retention/journal/restore rules are defined once in the canonical contract and must be rehearsed before backups are enabled.

`insufficient_evidence` identifies missing coverage and may show genuinely relevant sources without answering beyond them. `conflicting_evidence` cites both propositions and their effective dates/versions. A date alone does not establish policy precedence; only explicit supersession/effective metadata can explain which current policy is designated. Historical comparison mode says it includes superseded versions. Multi-passage answers require support for every material step. A model/provider outage remains distinguishable from missing evidence.
