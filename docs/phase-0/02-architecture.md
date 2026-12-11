# Evidoc — Architecture proposal

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.


Status: proposed; 2026-11-13. Scope and authority: [PRD](01-prd.md).

## Components and boundaries

Use a modular monolith: one Python package, one API process and one ingestion worker process built from the same source. PostgreSQL stores relational data, full-text indexes, embeddings, sessions, durable jobs and usage reservations. Original files live in a private local Docker volume behind a storage interface; a private object-storage adapter is deferred until deployment. React uses same-origin `/api/v1` routes through the Vite development proxy and later a TLS reverse proxy.

```mermaid
flowchart LR
    U[Employee browser] --> UI[React interface]
    UI --> API[FastAPI API]
    API --> AUTH[Session and membership checks]
    AUTH --> SVC[Document and conversation services]
    SVC --> DB[(PostgreSQL and pgvector)]
    SVC --> STORE[(Private originals)]
    DB --> WORK[Durable ingestion worker]
    WORK --> PARSE[Isolated parser subprocess]
    STORE --> PARSE
    PARSE --> EMB[Local CPU embedding adapter]
    EMB --> DB
    SVC --> RET[Scoped keyword and vector retrieval]
    RET --> DB
    RET --> GATE[Evidence and token budget checks]
    GATE --> LLM[Mock, Ollama or hosted adapter]
    LLM --> VALID[Answer and citation validation]
    VALID --> SVC
    API --> OBS[Redacted logs and usage metrics]
    WORK --> OBS
```

Browser, uploaded bytes, user prompts and model output are untrusted. API/worker are trusted application services with scoped database transactions. Parser subprocesses have no network or provider secrets. A hosted provider is a separate data processor/trust boundary; sending excerpts requires an explicitly enabled configuration.

## Module ownership

| Proposed module | Responsibility |
| --- | --- |
| `evidoc.api` | Pydantic contracts, authentication dependency, HTTP errors |
| `evidoc.auth` | Library adapters, session lifecycle, membership and role policy |
| `evidoc.services` | Use cases, transaction boundaries, publication/deletion orchestration |
| `evidoc.persistence` | SQLAlchemy models, explicitly scoped repositories, RLS context |
| `evidoc.ingestion` | Validation, parser adapters, source spans, chunking and worker |
| `evidoc.retrieval` | Lexical/vector candidates, fusion, evidence selection |
| `evidoc.inference` | Provider capability/budget contracts, mock and real adapters |
| `evidoc.storage` | Private byte storage; application-generated keys only |
| `evidoc.observability` | Redaction, traces, counters and cost estimation |
| `evals` | Offline corpus/questions, reproducible runs and human judgments |

HTTP routes never implement retrieval SQL directly. Repositories require a verified workspace context. Provider adapters accept bounded messages and return typed output/usage; they do not access storage or database credentials. Business repositories and the worker retain synchronous SQLAlchemy/psycopg transactions in sync handlers. The identity module alone uses SQLAlchemy AsyncSession/asyncpg to match the documented FastAPI Users adapter, in a separate small pool under `evidoc_identity`. Async authentication dependencies return only immutable actor/session identifiers, never ORM objects or sessions, to sync business handlers. There is no distributed transaction between the pools; recheck session validity and membership inside each tenant transaction and at response delivery. Never pass AsyncSession into a sync repository or block the event loop with inference/parsing. This is a proposed compatibility boundary, not a tested integration.

## Authentication and authorization

Preferred strategy: FastAPI Users for credential/user management and cookie transport, with a narrowly scoped hashed opaque-session Strategy extension and Evidoc CSRF boundary. Its stock database strategy is insufficient for hashed tokens. A separate P1.A feasibility check must pass before P1.2. Fallback is Authlib OIDC with an approved provider (local Keycloak is the first candidate), retaining local hashed sessions; it requires a reviewed scope/resource change, not an automatic switch. Disable public registration; seed fictional organizations/accounts only in the authorized identity milestone. Full mechanics, maintenance findings and fallback limitations are in [the decision record](03-technology-decisions.md#authentication-feasibility-cr-01).

| Operation | Member | Admin | Owner |
| --- | --- | --- | --- |
| Read active documents, originals, ask questions | Yes | Yes | Yes |
| Upload, replace, reprocess, delete documents | No | Yes | Yes |
| Read own conversations | Yes | Yes | Yes |
| Read others' conversations | No | No | No |
| Manage Member memberships | No | Yes | Yes |
| Grant Admin, transfer ownership, change provider/budget policy | No | No | Yes |

All workspace members can read that workspace's documents in the MVP. No global administrator bypass. Last-owner removal is prohibited; ownership transfer is atomic. Conversations are private to their creator, including from workspace owners. A user can belong to multiple workspaces; each conversation belongs to exactly one.

Require API membership checks and PostgreSQL RLS with `USING` and `WITH CHECK`, plus the concrete role/context design below. PostgreSQL has owner/superuser exceptions; RLS cannot replace grants or trusted identity handling. [PostgreSQL RLS](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

## Database role and context contract (CR-02)

| Role | Permissions and boundary |
| --- | --- |
| `evidoc_owner` | NOLOGIN schema/table owner; no application connection uses it. Can change schema/policies, so it is privileged even with FORCE RLS |
| `evidoc_migrator` | Offline LOGIN, NOINHERIT, explicitly permitted to SET ROLE owner for reviewed Alembic DDL; credentials absent from API/worker environments |
| `evidoc_identity` | LOGIN for async identity pool only; necessary user/password/session/preauth CRUD in private identity schema; no tenant document/chunk/conversation access, role creation or schema DDL |
| `evidoc_runtime` | LOGIN for sync business pool; minimum tenant-table DML subject to forced RLS and column/operation grants; own-membership reads, approved membership helper EXECUTE; no password/session-table SELECT, raw storage cleanup, job claim, TRUNCATE, DDL or privileged SET ROLE |
| `evidoc_worker` | Separate LOGIN; scoped ingestion DML under job/lease RLS and narrow claim/heartbeat/publication/cleanup EXECUTE; no passwords, membership administration, normal conversation reads or general cross-tenant content access |
| `evidoc_policy_fn` | NOLOGIN helper owner; bounded read access to membership/session-validity fields and workspace status via role-specific policies; no source content or DDL |
| `evidoc_job_fn` / `evidoc_cleanup_fn` | NOLOGIN helper owners; explicit policies/grants only for scheduler rows or tombstoned-target cleanup respectively; introduced in Phase 2, no global BYPASSRLS |

All login/helper roles lack SUPERUSER, BYPASSRLS, CREATEROLE and CREATEDB. Runtime identities cannot inherit/SET ROLE to owner, migrator or helper owners. Revoke PUBLIC schema CREATE and default PUBLIC function EXECUTE. No application TRUNCATE grants: RLS does not govern it. Grant extension installation only during approved provisioning/migrations.

Initial authentication reads only the private identity schema with parameterized email/token-digest lookups through the identity pool; this path intentionally has no tenant context. It is a trusted identity boundary, not a claim of per-user protection from identity-role compromise. Tenant transactions BEGIN, set `app.actor_id`, `app.workspace_id`, `app.session_id` using bound `set_config(..., true)`, and verify active session + user + membership. Values come from validated authentication, never client actor headers. `app.session_id` is an internal row UUID, not a bearer token. Pool rollback and transaction-local settings apply equally to async identity-adjacent and sync business paths. [Transaction-local settings](https://www.postgresql.org/docs/current/functions-admin.html).

Safe context accessors return NULL/false for absent, empty, malformed or unknown UUIDs; no permissive default tenant and no raw malformed value in errors. Actor-only own-membership/list-workspace reads require valid actor/session and cannot read other memberships. Tenant policy then requires row workspace match plus an active membership predicate. Avoid membership-policy recursion: runtime own-membership SELECT checks actor equality; bounded helper functions read membership rows using explicit helper-role policies, and return only booleans/minimal authorized membership fields. Membership mutation helpers check caller role and last-owner invariant internally. Identity validity helpers reveal only a boolean, never hashes. All tenant-table writes use WITH CHECK; conversation policies add creator ownership.

Security-definer helpers use a fixed trusted search_path with pg_temp last, fully qualified names, no dynamic SQL or caller-selected relation/path, and explicitly granted EXECUTE. Their role-specific policies cover only necessary data, never an unrestricted owner bypass. Worker claims return immutable target/workspace IDs plus a fresh lease capability; its digest is stored. Worker transactions bind job ID, lease capability, workspace and initiating actor. Policies validate active lease/target/generation; an arbitrary workspace setting alone cannot authorize processing. Cleanup executes only on an already tombstoned target with a valid cleanup lease; it can redact affected derived messages without granting the worker arbitrary conversation SELECT. Recheck upload-role authority before ingestion publication; cleanup remains valid system work if the original actor loses membership. Source/deletion state always overrides a lease.

Connections begin with no identity/workspace/job context and are returned only after COMMIT/ROLLBACK; reset hooks clear any session-level context, invalidate on reset failure, and never rely solely on default rollback to erase an accidental committed SET. Disallow unscoped/autocommit business operations. Keep pools separate by database role; do not switch shared connections between identities via SET ROLE. Validate success, exception, cancellation and pool reuse paths with actual role logins. Every isolation failure blocks milestone approval; detailed cases are in [security tests](07-security-and-privacy.md#real-postgresql-isolation-gate-cr-02).

**Limit:** application context settings are writable by code executing as that database role. SQL injection capable of arbitrary statements may forge actor/workspace/session context, including known internal session IDs, or misuse allowed helpers; the same application holds identity credentials. RLS here protects against ordinary missing-filter mistakes, not a fully compromised API/worker or arbitrary SQL execution. Parameterized queries, no raw client SQL, constrained grants/functions and separate credentials remain mandatory; stronger hostile-runtime isolation would need a different architecture and review.

## Ingestion and query flow

1. Authorize upload; stream bounded bytes to quarantine; hash and validate; create version and job transactionally after storage succeeds. Compensate/collect orphan files on failure.
2. A worker claims a job, extracts bounded spans, chunks and embeds into a staging ingestion run. It publishes only a complete, still-authorized generation in one transaction.
3. A question revalidates membership, reserves daily usage atomically and retrieves only active published generations of selected authorized versions.
4. Context assembly records exact evidence spans and ephemeral evidence IDs. Generation cannot select arbitrary documents or issue tool calls.
5. Validate model schema and citation mappings. Recheck membership and source availability before persisting and returning the answer. A deletion/revocation during inference cancels delivery of the affected answer.
6. A citation/source request independently rechecks authorization; possession of an ID or previous conversation never grants access.

Do not hold a database transaction open during parsing or inference. In-flight authorization is revalidated at delivery; bytes already delivered before revocation cannot be recalled. Define this boundary explicitly in tests.

## Consistency and operations

Jobs use a Postgres table, short `FOR UPDATE SKIP LOCKED` claims, leases, heartbeats, bounded retries and unique generation keys. Delivery is at least once; stages must be idempotent. Implement the narrow job-claim/cleanup privileges above only when Phase 2 introduces jobs. API roles cannot claim leases. Cleanup must be idempotent and able to continue after initiating-user revocation; it cannot republish deleted content.

Replacement creates an immutable version; successful publication atomically changes the document's current version. Failed replacement keeps the old version active. Reprocessing keeps the prior generation active until a complete new generation is ready. Compare mode can select retained superseded versions explicitly. Logical deletion denies source and all affected derived-answer access immediately at commit, not only search; cleanup targets 24 hours. Final delivery rechecks all prompt-source and ancestor-message dependencies. The [canonical deletion contract](04-data-model.md#deletion-contract-cr-06) governs history, multi-source answers, races and restore behavior.

No Redis, Celery, Kubernetes, vector service or agent framework initially. Reconsider a queue if measured polling/locking contention or distributed scheduling exceeds the simple worker's needs. Back up database and originals together; prove restore before any real customer pilot.
