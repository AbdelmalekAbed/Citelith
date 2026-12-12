# Private document originals — P2.1

## P2.3b.1 embedding cleanup

When a parent is logically deleted, embedding jobs and raw vectors immediately become ineligible. The existing manual reconciler now redacts vectors, text hashes, offsets and claim metadata before lexical chunks, spans and original files. Cancellation and in-memory release are bounded by the worker's batch and deadline. The manual 24-hour and backup-deletion limits remain in force. [Worker contract](embedding-worker.md)

## P2.3b deletion review

The embedding feasibility checkpoint reviewed the logical deletion and offline reconciliation paths. In a future authorized design, vectors and represented-text hashes must become unreadable with their parent in the logical deletion transaction. Offline cleanup must redact them before the lexical chunks they reference. The current operator workflow and manual 24-hour target continue to cover the shipped lexical and extraction data. [Feasibility and lifecycle decision](reports/P2.3b-semantic-hybrid-report.md)

## P2.3a derived indexing extension

The [indexing contract](indexing.md) adds exact canonical chunks and native lexical vectors under the same source-generation, session and parent eligibility rules. Original/extraction provenance remains immutable. Logical deletion denies all new derived reads immediately; the existing offline reconciliation now redacts chunk text, terms, offsets and hashes before span redaction and original purge. Committed source health is not an instantaneous filesystem oracle. Existing manual24h purge and backup/media limits remain. No original reparsing, model calls, embeddings or generated answers are introduced.

Completed2026-12-11; authorization2026-12-10. Local development only. The original P2.1 contract below remains; P2.1 is now approved locally and [P2.2a extraction](extraction.md) adds deterministic TXT/Markdown provenance. No embeddings, search or RAG. [Pre-implementation plan](decisions/P2.1-document-plan.md) and [implementation report](reports/P2.1-secure-document-foundation-report.md) distinguish specification, implementation and evidence.

[P2.2b binary sources](binary-sources.md) extend this workflow to supported PDF/DOCX with an isolated validation child before publication. The text upload behavior and exact-byte attachment flow remain applicable.

## Model and permissions

Alembic0004 follows0003. `documents` is a stable logical UUID with workspace/uploader, current-version composite FK, lifecycle generation and UTC creation/deletion/purge timestamps. `document_versions` has immutable version UUID, parent/workspace composite FK, ordinal, generated private key, original display filename, canonical type, byte size, SHA256 and storage lifecycle. First version only; replacement/version supersession remain deferred; explicit TXT/MD extraction runs are now separately defined in P2.2a. Unique workspace/hash over receiving/stored/missing prevents accidental live duplicates within one workspace. Distinct workspaces have independent objects; no shared byte deletion or global hash oracle.

`document_operations` stores actor/workspace/kind/key, request fingerprint, opaque document UUID and timestamp, no response JSON. Uploads and deletions require UUID Idempotency-Key. Same upload key/different normalized filename/type/actual bytes409; same valid currently accessible original200. New201; workspace-local hash duplicate200. Deleted/incomplete/missing resources never replay earlier private responses. Records retained at least24h, then bounded maintenance may expire them. Physical purge removes upload fingerprints while retaining the opaque request until expiry. Delete replay returns a content-free202 for the same actor/key/target; key reused for another target409. It still requires active membership and write role. A different key against an unavailable target404.

Active Member/Admin/Owner can read; only active Admin/Owner upload/delete. All operations revalidate server cookie session, workspace status and membership inside synchronous tenant transactions and at their final gate. Mutations use the existing CSRF/source-origin boundary. Archive/revocation closes future access; no new membership-admin API. Browser roles are display/control hints, never authorization credentials.

All three new tables ENABLE/FORCE RLS, owned by NOLOGIN evidoc_owner. Runtime restrictive guards require valid session, exact selected workspace and explicit workspace mode, AND command-specific policies/WITH CHECK. No context/discovery/foreign context returns no document rows. Runtime has column INSERT/UPDATE only, no ownership/DDL/TRUNCATE/physical DELETE/privileged SET ROLE. Identity cannot read these tables. Composite version and current-version FKs bind workspace **and parent document**. Lifecycle triggers preserve immutable provenance and prohibit resurrection, including under an intentionally broadened disposable-fixture column grant.

`document_write_ok` is a boolean owned by the existing non-owner policy helper, no source-content grant. `logical_delete_document(wid,did)` is a narrow SECURITY DEFINER owned by the non-owner NOLOGIN evidoc_cleanup_fn: exact trusted context, live session/membership/Admin-or-Owner, target lock and active target are required; output is only deletion timestamp/null. It exists because PostgreSQL SELECT policies also constrain UPDATE new-row visibility: broadening runtime visibility to deleted filenames would violate the intended boundary. PUBLIC EXECUTE revoked, fixed pg_catalog,pg_temp paths, qualified relations; no runtime membership in helper roles. Runtime publication can only transition receiving→stored/active; logical deletion goes through the scoped function.

The offline cleanup role reads necessary IDs/keys/lifecycle/hash/size, no original filenames/uploader/passwords. Its only content-metadata mutation is missing-state/tombstone redaction under policies/triggers; physical purge requires an already deleted parent. API never loads migrator/admin credentials. Offline existing migrator may assume the cleanup role; no new login/password or general runtime cleanup endpoint.

## HTTP contract

All routes under `/api/v1/workspaces/{w}/documents`, authenticated same-origin, no-store/nosniff. UUID selectors never grant access.

| Method/path | Result |
| --- | --- |
| POST collection | Raw file bytes, `Upload-Filename` UTF-8 percent-encoded display name, `Content-Type` text/plain for TXT or text/markdown/text/plain for MD; optional UTF-8 charset only. UUID Idempotency-Key and X-CSRF-Token. New201, current duplicate/replay200. |
| GET collection | items/next_cursor; default20/max100, after UUID cursor in UUID order; accessible active originals only, no foreign totals. |
| GET /{d} | Current original descriptor; unavailable/foreign404. |
| GET /{d}/versions/{v}/source | Reauthorized immutable original bytes, safe attachment/text/plain UTF-8/CSP sandbox/nosniff/no-store; no public/static file URL. Range unsupported416 after authorization; deleted/foreign404. |
| DELETE /{d} | UUID key/CSRF required.202 with document_id/deleted_at/cleanup_deadline(+24h)/cleanup_status=pending; no filename or fictional job. |

Descriptor: id/workspace_id/version_id/ordinal/original_filename/content_type/byte_size/sha256/uploaded_by/status/created_at. Never storage key or filesystem path. Generic problem+json errors, no raw validation input/SQL/credentials. Filename/MIME/UTF-8 invalid422 or unsupported415, oversized413, contention/quota429, storage faults503. Inaccessible workspace/object404. Members' prohibited mutation403. Upload limit counts received bytes independently of Content-Length, including chunked transfer.

Raw body is an explicit P2.1 adaptation from historical multipart/title/language/job202 design. No multipart spool or parser dependency; no optional interpretation metadata/update API yet. Stored means original bytes retained, **not extracted/indexed knowledge**. Only approved fields exist; P2.2a now authorizes its separate explicit extraction/run/preview endpoints; durable jobs still need separate authorization.

## Storage boundaries

Default `EVIDOC_DOCUMENT_STORAGE_ROOT=.storage/documents`, ignored and outside frontend/webroot. Vite filesystem serving is explicitly limited to frontend, with private storage/cache/secrets denied; anonymous @fs/plain/raw/url probes against actual fixture originals must fail. Root/staging/objects directories0700, files/control files0600, current-UID ownership; unsafe existing permissions rejected, never repaired automatically. Every path component opened relative to directory FDs with O_NOFOLLOW/O_DIRECTORY; final regular files additionally reject symlinks, hard links and unsafe modes. Generated UUID filenames only, never client paths. NFC display names1..160 letters/digits/spaces/dot/underscore/hyphen/parentheses, no leading dot, traversal, slashes, controls or header injection. A root's private .database marker binds exactly one database; a nonempty unbound directory is refused. Root overlap with frontend/source/secrets/metadata paths is refused. Host owner/root and a compromised same UID remain trusted.

Defaults: per-file2MiB, aggregate original+stage64MiB, reserve64MiB host free space, fewer than1000 files. `EVIDOC_DOCUMENT_MAX_BYTES` can lower the maximum (never exceed2MiB); `EVIDOC_DOCUMENT_STORAGE_BUDGET`2..256MiB. One nonblocking cross-process flock per root covers upload/reconciliation; competing mutation429. At most one partial, up to the file limit. An abandoned partial blocks new uploads until reconciliation expires it, rather than allowing unbounded partials. Limits are per configured local root, not a production per-workspace billing/quota system.

Incremental strict UTF-8 decoding handles multibyte chunk boundaries and retains original BOM/newlines. Reject empty, malformed UTF-8, NUL/unsafe ASCII controls and recognized binary signatures; declared MIME is never proof. UTF-8 HTML/Markdown syntax may be stored as inert original text, never rendered as trusted HTML. Streaming SHA256 from actual received bytes, chunks64KiB, no full server file read into RAM; upload timeout30s plus bounded non-abandoned filesystem/DB completion. Antivirus/CDR, hostile parser isolation and public-upload abuse controls remain future deployment gates. Use fictional local fixtures only.

Generated keys and the small storage interface permit a future private object adapter. It must preserve no-public-links, conditional publication, authorized streaming, independent copies/reference-safe cleanup, namespace binding and reconciliation; no S3 service is introduced now.

## Cross-resource consistency and recovery

1. Verify writer before accepting bytes; reserve storage lock/budget.
2. Stream to generated staging file, validate/hash, flush/fsync.
3. First short restricted transaction commits document/version receiving plus idempotency operation. Nothing downloadable/current yet.
4. Rename under pinned directory FDs on the same filesystem, refuse collision, fsync both directories.
5. Second freshly authorized transaction marks version stored and document active/current. Return only after commit. No DB lock/transaction is held during receiving.

There is **no DB/filesystem atomic transaction**. Before metadata commit: partial orphan; normal failure removes stage, hard process exit leaves bounded stage. After metadata commit/before rename: receiving with missing stage/blob. After rename/before publication: receiving with object. These are inaccessible; after1h offline maintenance tombstones and purges them, **never publishes after actor revocation**. A lost response after active commit is recoverable with the original key/file. Uncertain commit is never blindly compensated by deleting possibly committed originals.

Missing/corrupt active object: downloads fail closed, audit marks missing and returns a nonzero maintenance outcome; UI shows Original unavailable. No automatic resurrection/replacement. Operator can investigate or an authorized user explicitly delete/re-upload. Tombstone purge unlinks only its unique version key, then redacts filename/type/size/hash/key and records purged_at. If unlink succeeds then DB rollback/process interruption occurs, tombstone still denies and next run safely retries missing unlink. No unrelated directory removal/shared blobs.

Offline maintenance, with API stopped for a predictable full sweep (the lock also prevents overlap):

```bash
.venv/bin/python scripts/reconcile_documents.py --limit 100
```

Uses existing private migrator, assumes only restricted cleanup role. Prints counts and next_cursor UUID, never paths/content/credentials. For more than100 versions, repeat with `--after <next_cursor>` until examined0; restart a later sweep without after. Each invocation scans at most100 metadata rows and the root's bounded directory entries; deletes at most100 unreferenced aged files. Recent/referenced files do not consume deletion budget or starve aged orphans. Unknown names/symlinks/nonprivate files cause safe failure without removing them. No recursive or unrelated deletion. Missing/corrupt blobs and observed overdue24h obligations yield exit1; ordinary success0; faults1. Investigate safely, do not reset data/volumes or chmod around refusal.

Run regularly by the local operator; no worker/scheduler/deadline enforcement exists. Target physical purge by deletion+24h remains an operational requirement, and downtime does not relax immediate denial. Tombstone rows form the durable local cleanup obligation; no pretend running job/lease. Future scheduled cleanup must add narrow scoped leases/claiming and overdue alerting. A backed-up deployment must first implement external deletion-journal delivery/outbox and fail-closed replay/purge/session invalidation before restore reopening. No backup/restore or full future-derived-content propagation is claimed.

Deletion and each download eligibility/chunk take the same shared/exclusive document advisory guard. Fresh authorization occurs before open and each64KiB chunk; no transaction survives network yield/backpressure. Delete commit denies new authorization; streams stop best effort on later deletion/revocation. Bytes already authorized/delivered cannot be recalled, and a final guard→network delivery gap remains. Checksums/size verified with bounded reads before headers, with browser-side checksum verification before attachment save. No range shortcut. The response owns the opened descriptor and closes it in an unconditional finally, including ASGI2.4 disconnect before headers/iterator start and failed body sends; generator/background cleanup alone is insufficient.

## UI and retries

Selected workspace shows real list/empty state, display name/type/size/stored-or-unavailable, cursor Load more, file chooser, announced upload/check feedback, authorized original attachment download, owner/admin delete confirmation. No preview, search, extraction progress percentage, dashboard or AI. Members receive read controls only.

Existing SessionClient owns HttpOnly cookies, CSRF memory, Web Lock and invalidation. Shared bounded transport now preserves arrayBuffer original bytes (including BOM); all original regressions are required. Document POST/DELETE deliberately have **no automatic403 or ambiguous replay**: a document role change can reject publication after receiving metadata. Explicit retry keeps the key/file or delete target. Duplicate submits disabled synchronously. No blind fresh-key POST after loss.

Only identity/workspace/request/target UUIDs persist in URL fragments; no file contents/names/hash/roles/tokens/browser storage. Refresh requires original file reselection under the same pending key. Confirmed logout/account change clears scope; workspace selection change/leaving/removing URL can discard that request preference, so inspect the freshly authorized list before intentionally starting again. Workspace-local byte dedup remains server-side. Explicit Clear reviewed request requires acknowledgement and sends no mutation. Names and file objects remain memory-only and disappear on component unmount. Session uncertainty/switch/revocation hides protected state and rejects late responses; focus/visible session polling reauthorizes, not a promise of instant global notification.

## Local reproduction and checks

Use existing private setup, running PostgreSQL and locked Python/Node; no Docker access required for already-running DB. First provision offline role, then migrate. Never downgrade/reset main:

```bash
.venv/bin/python scripts/provision_document_role.py
.venv/bin/alembic upgrade head
.venv/bin/python scripts/check_document_database.py
.venv/bin/python scripts/auth_test_database.py create
EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 EVIDOC_RUN_TENANT_TESTS=1 EVIDOC_RUN_DOCUMENT_TESTS=1 .venv/bin/pytest
.venv/bin/python scripts/check_document_integration.py
.venv/bin/python scripts/check_auth_integration.py
.venv/bin/python scripts/check_tenant_integration.py
.venv/bin/python scripts/check_integration.py
.venv/bin/python scripts/prepare_browser_identity.py
.venv/bin/python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
.venv/bin/python scripts/cleanup_document_browser.py
.venv/bin/python scripts/auth_test_database.py drop
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/mypy
python3 scripts/check_docs.py
```

Run DB suites/browser fixtures sequentially; do not reseed the shared fixture while Chrome runs. Chrome uses `.cache/p2.1/browser-storage` bound to its recorded disposable DB, never main. Cleanup fixture blobs only with the guarded script after browsers/servers stop, then guarded DB drop. Genuine main data is never seeded/reset by these commands. Gates force real DB flags, exact counts and essential test names, reject skipped/missing/failure/error; browser runner requires original6 auth+4 workspace+4 document, no retries/skips/flaky. CI wiring is separate from remote Actions execution.

Manual human browser checklist (not an accessibility/TLS certification):

- With an explicitly created local account, select a workspace; verify genuine empty/list state and keyboard-labeled file chooser.
- Upload small fictional UTF-8 TXT/MD; refresh, inspect type/size/state and download exact original as attachment; markup never executes.
- Confirm deletion; verify list/detail/source deny access, then run offline maintenance and inspect redacted tombstone/removed bytes through approved diagnostics.
- With guarded isolated member/foreign fixtures, verify read-only controls and denied foreign reads; switch workspace/log out/revoke membership and confirm names disappear on authorization refresh.
- Reject binary/malformed/oversized content; simulate uncertain mutations only in the disposable test setup and explicitly retry original request.
- Check390px layout, focus/announcements and no horizontal scrolling. Public TLS/CSP/proxy/malware-scan/backup/restore/assistive-technology review remain separate gates.

Primary semantics checked against [PostgreSQL18 policies](https://www.postgresql.org/docs/18/sql-createpolicy.html), [function security](https://www.postgresql.org/docs/18/sql-createfunction.html) and [Python3.13 FD-relative filesystem operations](https://docs.python.org/3.13/library/os.html#files-and-directories), supplemented by actual local tests. No comprehensive current dependency/advisory or production security certification.

Development server filesystem restrictions follow [Vite server.fs](https://vite.dev/config/server-options.html#server-fs-allow), verified locally; they are not a public deployment configuration.


## P2.2a derived-content extension

[Extraction contract](extraction.md) now binds one immutable run/compact span to the exact workspace/document/version/generation and extractor profile. Upload still stores only originals; extraction is an intentional separate POST. Existing originals APIs, storage limits and roles remain. The final extraction publication uses the same document advisory guard as logical deletion and revalidates authority/source eligibility.

Deleting a document immediately closes status/preview/raw-runtime run/span access through forced parent-bound RLS. Offline reconciliation redacts canonical text/offset arrays/input-output hashes/counts/error metadata and retains only opaque lifecycle tombstones before original purge. It recovers stale attempts under its existing numeric/ID-only cleanup identity, never text SELECT. Failed cleanup can be repeated after revocation without touching unrelated content. The24h manual target and cross-resource/backup limits above remain; no future chunks/embeddings/citations/answers exist.
