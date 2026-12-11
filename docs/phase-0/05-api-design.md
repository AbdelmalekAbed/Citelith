# Evidoc — Proposed API contracts

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.


Status: design, not implemented OpenAPI. Base path `/api/v1`; JSON uses snake_case, UUIDs and RFC 3339 UTC timestamps. All workspace routes verify membership; conversation routes also verify creator. Role policy: [architecture](02-architecture.md).

## Main routes

| Method and path | Contract / permission |
| --- | --- |
| `GET /auth/csrf` | No-store pre-login/session CSRF bootstrap; short-lived anonymous handle before login, no identity disclosure |
| `POST /auth/login` | Library-compatible form username (email)/password + CSRF/origin protection; sets HttpOnly cookie; generic 401 on credential failure |
| `POST /auth/logout` | Revoke current session, clear cookie; CSRF required |
| `GET /auth/me` | Current identity and authorized workspace memberships |
| `GET /workspaces` | Cursor-paginated memberships only |
| `GET /workspaces/{w}` | Workspace metadata and caller permissions |
| `GET /workspaces/{w}/members` | Admin/Owner, minimal identity fields |
| `POST /workspaces/{w}/members` | Admin/Owner, existing local account only; role limits apply |
| `PATCH /workspaces/{w}/members/{user}` | Owner for privileged roles, Admin for Members; cannot remove last owner |
| `DELETE /workspaces/{w}/members/{user}` | Same role constraints; revokes workspace access immediately |
| `GET /workspaces/{w}/documents` | Cursor pagination, status/language/name filters |
| `POST /workspaces/{w}/documents` | Admin/Owner; multipart `file`, `title`, optional language/effective-date; 202 version/job descriptor |
| `GET /workspaces/{w}/documents/{d}` | Version list, current version, safe processing state |
| `POST /workspaces/{w}/documents/{d}/versions` | Admin/Owner; multipart replacement, optimistic concurrency; 202 |
| `POST /workspaces/{w}/documents/{d}/versions/{v}/reprocess` | Admin/Owner; 202 job; published prior generation remains active |
| `DELETE /workspaces/{w}/documents/{d}` | Admin/Owner; 202 after logical deletion and durable cleanup queue; immediate source and affected-history denial |
| `DELETE /workspaces/{w}/documents/{d}/versions/{v}` | Admin/Owner; 202; deleting current version requires explicit document deletion or a replacement selection |
| `GET /workspaces/{w}/documents/{d}/versions/{v}/source` | Authorized file stream; PDF byte ranges; safe disposition; private/no-store |
| `GET /workspaces/{w}/documents/{d}/versions/{v}/spans` | Bounded page/section/line selector; extracted source view |
| `GET /workspaces/{w}/jobs/{j}` | Target-access check; status, stage and safe error, no storage paths |
| `GET, POST /workspaces/{w}/conversations` | List own / create own conversation |
| `GET /workspaces/{w}/conversations/{c}/messages` | Cursor-paginated own messages; dependency-deleted answers return content-free unavailable markers |
| `POST /workspaces/{w}/conversations/{c}/messages` | Own conversation; bounded generation; server selects approved retrieval config |
| `DELETE /workspaces/{w}/conversations/{c}` | Own conversation; removes content, queues derived cleanup |
| `GET /workspaces/{w}/citations/{id}` | Caller owns message; recheck source availability; server-generated navigation target |
| `GET /workspaces/{w}/usage` | Caller usage; aggregate workspace usage for Owner only |
| `PATCH /workspaces/{w}/settings` | Owner; bounded policy changes within deployment-wide ceilings, no secrets returned |
| `GET /health/live`, `GET /health/ready` | Minimal health; no credentials, database names or internal diagnostics |

No public registration/reset-email or workspace-creation endpoint in the seeded local demo. Their public lifecycle and email delivery need separate scope. Settings/administration UI may wait until Phase 4; relevant backend enforcement cannot wait.

## Authentication bootstrap (CR-01)

Preferred library/Strategy and async-identity/sync-business boundary are defined in [the technology decision](03-technology-decisions.md#authentication-feasibility-cr-01); not yet compatibility-tested. `GET /auth/csrf` returns 200 `{csrf_token, expires_at}` with `Cache-Control: no-store`. Anonymous callers receive an HttpOnly, host-only preauth cookie whose random handle is stored only as a digest, bound to a separate CSRF digest and 10-minute expiry. No permissive CORS; cap bootstrap requests/storage. The browser stores the returned token in memory, not a URL.

`POST /auth/login` uses the library's OAuth2 form contract: `username` contains the email, `password` the password; never accept a second conflicting actor field. Require preauth cookie, matching `X-CSRF-Token` and trusted Origin/Referer before validating credentials. Successful login returns 204, consumes preauth, rotates an unrelated 8-hour opaque session cookie and clears preauth cookie. Then authenticated `GET /auth/csrf` provides the new session-bound CSRF token. Authenticated mutations/logout require that token and source-origin validation. Invalid CSRF/origin is generic 403; invalid credentials/session is generic 401. Replayed consumed preauth cannot establish another session. Expiry and logout are enforced server-side, not merely via cookie Max-Age. Cookie flags/local-development exceptions follow [security](07-security-and-privacy.md).

Identity/schema feasibility (P1.A) is separate from tenant authorization (P1.2). No public auth endpoints or login are promised by P1.1. Fallback OIDC routes would require a reviewed API amendment after a failed preferred-strategy check.

## Deletion and history responses (CR-06)

Follow the [canonical deletion contract](04-data-model.md#deletion-contract-cr-06). Deletion response includes `deleted_at`, `cleanup_deadline` (24 hours later), `cleanup_status` and polling job URL. 202 means access is denied and cleanup queued, not that bytes have been erased. In a backed-up deployment, deletion-journal acknowledgement is additionally required; journal failure returns safe retryable 503 while the already committed tombstone remains active. Retrying the idempotency key completes acknowledgement without restoring access. Cleanup failure/overdue status remains visible to authorized administrators.

After logical deletion, ordinary source/version/search lookups return 404; an authorized creator's previously issued citation can return content-free 410 `source_unavailable`. Both require current membership and conversation ownership; foreign requests remain 404. History returns `status: source_unavailable` with null/omitted `answer`, empty `claims/citations`, and a generic limitation, never an old excerpt or filename. A multi-source answer affected by one deletion is withheld in full, including previews/derived titles and dependent later generations. Deletion guards run on response serialization and idempotency replays, so stored earlier JSON cannot bypass current source state. All history/source/citation responses are private/no-store. Existing downloaded bytes cannot be recalled; each new HTTP range request reauthorizes.

## Upload and job contracts

Example upload response (symbolic UUID placeholders, not executable fixtures):

```json
{
  "document_id": "<uuid>",
  "version_id": "<uuid>",
  "status": "queued",
  "deduplicated": false,
  "job": {"id": "<uuid>", "status_url": "/api/v1/workspaces/<w>/jobs/<j>"}
}
```

Duplicate upload returns 200 with `deduplicated: true`, the authorized existing version and its current status; it does not force reprocessing. New work returns 202 and `Location` for polling. Require `Idempotency-Key` on uploads, replacements, reprocess, document/version deletion and question submission; scoped to actor/workspace/route, store request hash and result for 24 hours. Same key/different payload returns 409. Replays reauthorize current source/dependency state and do not incur another model call or daily reservation. Use `If-Match`/revision checks for replacement/settings/membership changes.

Job response: `id`, `type`, `status`, `stage`, `completed_units`, `total_units` (nullable), `attempt`, `updated_at`, `error: {code, message, retryable}` or null. Statuses: `queued/running/retry_wait/succeeded/failed/cancelled`; stages: `validating/extracting/chunking/embedding/publishing/cleaning`. Do not invent percent complete when totals are unknown. UI polls every two seconds with backoff and stops at terminal state.

Internal job payloads contain trusted IDs and immutable generation/profile/config identifiers, never arbitrary filesystem paths, commands or serialized Python objects. Worker checks tenant, initiating permissions, document tombstone and generation before work and publication. Query-embedding jobs are ephemeral, prioritized and scoped to the conversation/request; no public arbitrary-job execution route.

## Question and answer contracts

```json
{
  "content": "Which warranty conditions apply to the AT-200?",
  "scope": {"mode": "current", "document_ids": []}
}
```

Empty document selection means all current documents in this workspace. `mode: compare` accepts two explicit `version_ids`; every ID is independently authorized. Client cannot supply workspace filters, provider IDs, raw prompts, SQL, token ceilings, or evidence IDs. Maximum question length: proposed 2,000 characters plus provider-aware token validation.

Response 201:

```json
{
  "message_id": "<uuid>",
  "status": "answered",
  "answer": "The stated conditions are ... [1]",
  "claims": [{"id": "claim-1", "text": "The stated conditions are ...", "citation_ids": ["<uuid>"]}],
  "citations": [{
    "id": "<uuid>", "document_id": "<uuid>", "version_id": "<uuid>",
    "title": "AT-200 warranty", "location": {"kind": "pdf", "page_index": 3, "page_label": null},
    "excerpt": "<validated source substring>",
    "source_url": "/api/v1/workspaces/<w>/documents/<d>/versions/<v>/source#page=3"
  }],
  "limitations": [],
  "usage": {"input_tokens": 900, "output_tokens": 120, "estimated_cost_usd": null, "usage_known": true},
  "request_id": "<uuid>"
}
```

This is an illustrative contract, not a generated answer or measured token result. DOCX locations use heading/paragraph/table coordinates; text/Markdown use line intervals. Answer statuses are `answered/insufficient_evidence/conflicting_evidence`. Abstention is a normal 201 assistant message with a limitation reason and no unsupported claims. Conflicts preserve citations for both sides. `claims` is the validated source of rendered answer text, preventing uncited factual prose outside the claim structure.

Provider/schema/timeouts are HTTP errors and record a failed generation state, not a fabricated assistant answer. Begin with bounded non-streaming responses (60-second total deadline); display pending state and support safe retries. If later adding streaming, withhold unvalidated answer text/citations and recheck authorization before delivery.

## Errors and limits

Use `application/problem+json`: `type` (stable problem URI), `title`, `status`, safe `detail`, `instance` (request path without secrets), `code`, `request_id`, optional field `errors`. Wrap Pydantic/library failures consistently; redact input values. 401 unauthenticated; 403 authenticated workspace member lacking a role; 404 missing or foreign workspace/object to avoid enumeration; 409 stale revision/idempotency conflict; 413 size; 415 unsupported type; 422 validation/unprocessable extraction; 429 rate/daily/in-flight limit; 502 malformed provider output; 503 unavailable provider or embedding worker; 504 deadline. Retryable 429/503 include `Retry-After` where meaningful.

List defaults: 20 records, max 100; opaque workspace-bound cursor; stable `(created_at,id)` ordering. Search/preview/source endpoints use the same membership rules. No public unrestricted chunk-search endpoint is needed; offline evaluation invokes the same retrieval service with a verified fixture actor.
