# Deterministic text extraction and source provenance — P2.2a

## P2.3a derived indexing extension

The [indexing contract](indexing.md) adds exact canonical chunks and native lexical vectors under the same source-generation, session and parent eligibility rules. Original/extraction provenance remains immutable. Logical deletion denies all new derived reads immediately; the existing offline reconciliation now redacts chunk text, terms, offsets and hashes before span redaction and original purge. Committed source health is not an instantaneous filesystem oracle. Existing manual24h purge and backup/media limits remain. No original reparsing, model calls, embeddings or generated answers are introduced.

2026-12-11, local development. The user approved P2.1 and authorized only bounded TXT/Markdown extraction, source provenance and derived-content deletion. [Stage A review and plan](decisions/P2.2a-extraction-plan.md) precedes implementation. [Original-document contract](documents.md) still governs uploads/downloads/deletion. This contract covers the approved P2.2a text profile.

[P2.2b format-aware extraction](binary-sources.md) extends this route and lifecycle to PDF and DOCX. The text profile below retains its original line, byte and code-point coordinates.

## Canonical representation

Extractor `evidoc-text`, version `1.0.0`, configuration SHA-256 `d7b3c43233205bf9c7f49a67d634dbb3ca02e1820f763c28e2ef77805829e135`. The policy fingerprint covers UTF-8/BOM/newlines/Unicode/line/size/empty-result rules; changing them requires reviewed new provenance, never replacement of an existing published run.

1. Read through the existing private FD-relative original interface. Close the descriptor in `finally`. Additionally hash and size-check the exact bounded byte buffer that will be decoded, even though the existing interface already scans and rewinds it. No unchecked subsequent read.
2. Strict UTF-8 decoding removes exactly one leading UTF-8 BOM. Interior U+FEFF is preserved. Reject invalid UTF-8 and prohibited control bytes; existing upload validation remains.
3. Replace CRLF and standalone CR with LF. Preserve Unicode exactly: no NFC/NFKC, no accent folding, grapheme merging, trimming, whitespace folding or Markdown interpretation. U+2028 is an ordinary retained character. Tabs and empty lines remain.
4. Lines are one-based and split only on normalized LF. A terminal LF creates a final empty line. Unicode offsets are zero-based Python Unicode code points, with exclusive ends. They are neither UTF-8 bytes nor JavaScript UTF-16 code units nor grapheme indices.
5. Byte locators are zero-based exclusive-ended ranges in the immutable original. The BOM occupies bytes0–2; the first content range starts at3 when present. Each original line range includes its CRLF/CR/LF terminator, if any. Canonical line ranges include normalized LF. Final empty lines may have zero-length ranges.
6. Preserve Markdown as inert source text. No HTML/links/resources are interpreted or fetched. The canonicalizer can represent empty/blank input faithfully; publication rejects an empty/all-whitespace result with `empty_text`. The original remains available and no source span is published.

One immutable compact span holds the text and three bounded integer arrays: canonical line starts, original byte starts, original byte ends. A span binds workspace, logical document, immutable version, run UUID and source generation through composite FKs. Extractor identity/version/configuration belong to its referenced immutable run. This is provenance, not semantic chunking or a complete citation/answer implementation. TXT/Markdown have no page numbers or invented heading hierarchy.

Fictional original bytes `EF BB BF C3 A9 0D 0A 42 0D 43 0A` are BOM + `é\r\nB\rC\n`. Canonical text is `é\nB\nC\n` (six code points). Canonical starts `[0,2,4,6]`; byte starts `[3,7,9,11]`; byte ends `[7,9,11,11]`. Line2 canonical `[2,4)` is `B\n`; original `[7,9)` is `B\r`. Applying the declared newline rule reproduces the canonical passage exactly. An arbitrary clipped preview can begin inside a line: its `preview_start/end` describe that clip; original byte ranges still describe the entire original line, not a fictitious byte-exact subrange. Tests reconstruct every declared complete line under this policy, including multibyte/decomposed Unicode.

## Runs, publication and recovery

Migration `0005_extraction` adds `ingestion_runs` and `source_spans`, plus `extract` operation kind. One version/profile has one run and at most one span; successful runs are immutable and reused for new authorized requests. Actor/workspace/key fingerprints bind exact document/version/configuration, with no cached text response. Changed target under the same key conflicts409.

An explicit POST claims/commits a running attempt before file/CPU work. The existing nonblocking private-root flock serializes upload/extraction/offline reconciliation across local processes. Decode/index construction holds no database transaction. The final transaction takes the document advisory lock shared with deletion, revalidates current session/membership/Owner-or-Admin role, exact source generation/hash and the current attempt token, inserts a complete span and transitions to succeeded atomically. A deferred constraint checks complete text/count/checksum. Readers never see a partially published result. Logical deletion or authority loss before that boundary denies publication.

A safe error records failed status if the actor remains authorized. Lost authority may leave running metadata inaccessible until offline maintenance. After60s a stale running attempt can be failed as interrupted by maintenance, or explicitly retried under fresh authority/token. There are at most three attempts per run, no automatic retry, worker or background task. A real process-exit test proves durable claim recovery; actual AnyIO request cancellation proves no partial span and releases the root lock. The API's cooperative10s processing budget checks bounded stages/lines and final publication; existing database statement/lock timeouts also apply. This is not a hard realtime bound on OS calls or a durable-job lease.

## Authorization and source health

Both tables ENABLE/FORCE RLS and are owned by NOLOGIN `evidoc_owner`. Runtime has only necessary column grants; no physical DELETE/TRUNCATE/DDL/privileged SET ROLE. Policies require exact current workspace, validated current session/membership, live parent/current version and matching generation; Members read, Owners/Admins request extraction. Composite FKs prevent workspace/parent/version substitution. Unscoped/discovery/foreign/malformed contexts cannot read text or run descriptors. Identity credentials cannot process business content.

Fixed-path functions revoke PUBLIC execution. Source eligibility/transition/completeness are SECURITY INVOKER. The non-owner NOLOGIN cleanup role owns only narrow SECURITY DEFINER capacity and writer-authorized source-fault helpers, without schema CREATE or runtime role membership. It can read only lifecycle IDs/counts/sizes, never canonical text or offset arrays; redaction UPDATE is allowed only for already deleted parents. A trigger separately denies purging a stale run under an active parent. The global capacity function returns no count/text and runtime cannot execute it directly.

Missing/corrupt originals deny extraction and preview. A writer's extraction/replay detection invokes a narrowly scoped source-fault helper to mark that exact version missing; offline reconciliation detects it too. Committed missing state suppresses previous runs/spans through RLS. Preview verifies bytes even for a previously successful run and denies that response on failure. Members remain read-only: their preview does not gain source-state mutation. The database is not a filesystem oracle; arbitrary raw SQL can observe the last committed health state until a writer/maintenance records a disk fault. No automatic file substitution/restoration occurs.

Existing trusted-runtime/custom-GUC limitations remain: arbitrary compromised runtime SQL can forge a known valid actor/session context. Superuser/owner changes, FK existence signals and already delivered bytes lie outside this boundary. Authorization is rechecked before response publication, not a promise to recall bytes delivered before revocation.

## Limits

| Resource | Bound and behavior |
| --- | --- |
| Original | Existing2MiB per file;64MiB private-root budget retained |
| Decoded/canonical text | At most1,048,576 code points each; canonical UTF-8 at most2MiB |
| Rows/locators | One span/run, at most4096 lines; three compact bounded arrays |
| Work | Cooperative10s budget, cancellation checkpoints; one local root processing lock, contention429 |
| Attempts | Three per immutable run; recent running conflicts409; stale threshold60s |
| Derived storage | Global32MiB sum of generated `UTF8 bytes + 12*lines + 96`; at most256 nonpurged runs; locked metadata-only trigger, excess429 with rollback |
| Preview | At most4096 code points and20 line fragments; explicit server `next_offset` |

The32MiB cap is logical payload accounting, not total PostgreSQL disk size, indexes, WAL, dead tuples or backups. Purged opaque tombstones and existing operation records retain lifecycle overhead. No derived filesystem copy is created. Real integration cases reach the32MiB and256-run limits. Local canonicalizer observations are in the report; they exclude API/DB/storage and do not certify production throughput/memory.

## API and UI

Under `/api/v1/workspaces/{w}/documents/{d}/versions/{v}/extraction`:

| Method | Contract |
| --- | --- |
| POST | Empty body, UUID Idempotency-Key, existing authenticated cookie/CSRF/Origin. Intentional extraction201; immutable authorized replay200. No implicit upload extraction. |
| GET | Authorized `not_requested/running/succeeded/failed` descriptor with run/profile, hashes/counts/safe error; unavailable/foreign/deleted404. |
| GET /preview?offset=0&limit=4096 | Bounded inert text fragments plus run/span/parent IDs, full-line canonical/original-byte locators and preview clip offsets; next cursor or null. |

Response generation inherits no-store/nosniff and generic problem errors. No storage paths, SQL details, raw exception or source content in logs/errors. No arbitrary status/body/query interpretation. Original endpoints stay intact.

Document **Inspect text** intentionally fetches status. Owners/Admins see **Extract text**; Members see only published preview. Check status, explicit same-key retry and continuation are separate actions. No auto-POST on403, timeout, network fault or refresh. Scoped noncredential account/workspace/document/version/request UUIDs alone can persist in the URL fragment; no text/name/hash/token is stored there or in local/sessionStorage. A lost response may have committed; refresh checks authorized state and explicit retry uses the original key. Clearing a reviewed intent requires acknowledgement.

React text nodes render literal markup; no Markdown renderer/dangerouslySetInnerHTML. Known logout/session uncertainty/account/workspace/access changes conceal the preview; stale response epochs cannot restore it. Poll/focus/check notification limits remain as in the existing workspace client. The preview is a bounded source inspection, not a full viewer or chat UI.

## Deletion and maintenance

At logical deletion commit, parent status/generation immediately deny run status, preview and raw restricted-runtime text/spans. The final publication lock/generation checks prevent resurrection. Inaccessible rows are not physically erased yet. Offline existing `scripts/reconcile_documents.py --limit 100` assumes the restricted cleanup role, redacts canonical text/arrays/input-output hashes/counts/error metadata and marks opaque run/span tombstones before original purge. It also handles stale attempts without reading text. Retry is idempotent after filesystem/transaction faults and after initiating actor revocation; unrelated results are preserved.

Repeat with `--after <opaque-next-cursor>` when returned by the CLI. The24h physical purge target remains an operator obligation; no scheduler/enforced SLA, backup deletion journal, chunk/embedding/citation/answer-history deletion is implemented. No cross-resource atomic transaction is claimed. See [setup](setup.md) and [deletion requirements](phase-0/07-security-and-privacy.md).

## Verification and manual review

Use the commands in [setup](setup.md) and [P2.2a report](reports/P2.2a-text-extraction-report.md). The dedicated gate requires all54 exact identities in `scripts/extraction_cases.json`, with no missing/substituted/duplicated/skipped/failed/error cases or missing/malformed report. Seven synthetic gate parser tests do not count as PostgreSQL evidence. Frontend component tests use mock HTTP; actual Chrome uses the restricted backend, real PostgreSQL and private recorded fixture storage. Local CI-equivalent execution is distinct from unexecuted remote GitHub Actions.

Manual browser checklist: sign in with an intentional development account; select a workspace; upload fictional UTF-8 TXT/MD; inspect and intentionally extract; verify literal markup, blank lines and line numbers; continue a long preview; refresh/check; test Member read-only behavior with separately authorized setup; delete and check preview disappearance. Check narrow/mobile viewport, keyboard order and screen-reader announcements. Automated Chrome/screenshot inspection does not substitute for a human accessibility audit. No main account or document is created automatically.
