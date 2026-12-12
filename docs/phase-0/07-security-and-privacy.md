# Evidoc — Security and privacy design

## P2.3b.2 implementation note

Current search applies restricted-role eligible parent sets before lexical or cosine ranking. Separate current source and job checks under document locks and session/membership revalidation close access before delivery. Local model RPC uses an owner-private same-host capability and a bounded single-query connection. Query and result history stay out of storage and application telemetry. Review the approved runtime trust boundary and remaining operations blockers in [the retrieval contract](../retrieval.md).

## P2.3b.1 implementation note

Durable embedding jobs use a separate LOGIN with scoped fixed-path functions and a contained, credential-free native process. Current lease, session, writer authority and exact source generation govern plaintext page and vector publication access. Forced RLS denies deleted vector payloads and the existing operator cleanup redacts them before parent chunks. See the concrete [worker security and operation contract](../embedding-worker.md).

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


The [P2.2b format and security contract](../binary-sources.md) documents the Linux seccomp parser boundary, limits and derived deletion for the authorized PDF/DOCX increment.

P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.


Status: controls and tests proposed, none implemented. Security is required from Phase 1; Phase 5 expands coverage and adversarial testing. This is not a compliance attestation.

## Trust and isolation

Protect credentials/sessions, workspace documents, extracted text/vectors, conversations, citations and provider keys. Untrusted actors include unauthenticated visitors, malicious members, compromised source files and prompt authors. Models and provider outputs have no authority to choose permissions or perform actions. Infrastructure administrators remain a privileged trust boundary; shared-database isolation does not protect against a database superuser compromise.

The API authenticates an actor, looks up active membership and creates a verified workspace context. All tenant reads/writes use it; RLS and composite workspace FKs provide defense against application mistakes. Membership/session/role revocation is checked on every request, tenant transaction and before in-flight answer delivery. Missing/empty/malformed/unknown context denies access; connection pools must not retain settings. The [role/context contract](02-architecture.md#database-role-and-context-contract-cr-02) is normative for owner/migrator, identity/runtime/worker and narrow helper grants. Initial authentication is a trusted private-schema path without tenant context; own-membership listing checks actor/session before workspace selection. Membership helpers avoid recursive policies. Worker/cleanup capabilities authorize only leased targets and never an arbitrary caller-selected path.

Tenant GUCs are not unforgeable credentials: arbitrary SQL injection under a runtime role can change them or abuse permitted functions. RLS is defense against missing filters, not isolation from a compromised application/identity connection. Use bound parameters, no raw client SQL/dynamic helper SQL, fixed trusted helper search_path, revoked PUBLIC function EXECUTE/CREATE and separate least-privilege role pools. No runtime/helper BYPASSRLS, superuser, DDL, TRUNCATE or SET ROLE to privileged roles. A no-login owner or migrator can change policies and remains privileged; never test only as that owner and call it proof of runtime isolation.

## Real PostgreSQL isolation gate (CR-02)

Use actual LOGIN credentials for `evidoc_runtime`, `evidoc_identity` and `evidoc_worker` in integration tests, with owner/migrator only for fixture provisioning. Assert session_user/current_user and pg_roles flags before running cases. A failed isolation test blocks milestone approval; no average quality result can override it.

| Case | Required result | First gate |
| --- | --- | --- |
| No context, empty values, malformed UUID, unknown actor/session/workspace | Zero tenant rows; writes rejected, no default tenant or raw error disclosure | P1.2 |
| Valid A actor + B workspace, expired/revoked session or inactive membership | No tenant read/write; own-membership listing cannot list another actor | P1.2 |
| A/B alternating over pool size one, after commit/rollback/error/cancellation | Fresh context required each time; connection reset clears injected session-level leftovers or discards connection | P1.2 |
| Cross-tenant insert/update/FK, member role escalation, last-owner concurrent removal | WITH CHECK/FKs/role policy deny; exactly one valid owner remains | P1.2 |
| Runtime SET ROLE, DDL, TRUNCATE, identity-table SELECT, forbidden helper EXECUTE | Permission denied; runtime cannot alter RLS or read password/token hashes | P1.2 |
| Identity-role access to sources/chunks/conversations | Permission denied despite ability to manage identity records | P2.1 onward as tables appear |
| Worker claim versus runtime claim; arbitrary target/stale/wrong lease or generation | Runtime EXECUTE denied; worker only processes its valid target; no foreign content | P2.1/P2.2 |
| Helper search_path shadowing, caller paths, unauthorized helper calls | No spoofed relation/function lookup; no uncontrolled cross-tenant result | P1.2 for membership; P2 for jobs |
| Cleanup after actor revocation, undeleted target or unleased target | Valid tombstoned-target purge succeeds without message SELECT; invalid purge denied | P2.1, expanded P3.2 |
| Foreign source/citation/job/chat IDs and foreign retrieval canary | No metadata/content in API, ranks or provider spy payload; creator-only history holds even for Owner | As each route appears; full P3.3 |

SQL-injection tests must additionally demonstrate/document the trust limit of forged context in an isolated fixture; do not label a forged actor/session accepted by arbitrary SQL as a protected boundary. No production data or broader schema grants for the test.

| Threat | Initial control | Deterministic verification |
| --- | --- | --- |
| Guessed foreign UUID / forged workspace ID | Authorized parent lookup, RLS, generic 404 | Substitute IDs on every list/detail/source/citation/job/chat route |
| Global search or citation leak | Scope before ranking and before prompt assembly; citations resolved server-side | Foreign canary absent from candidates, provider spy payload, answers and source reads |
| Privilege escalation / membership races | Server role matrix, last-owner guard, delivery recheck | Member mutations denied; concurrent owner removal; revocation during inference |
| Cross-request pool contamination | Transaction-local actor/workspace, fail-closed policies | Alternate A/B actors on reused connections; missing context fails |
| Prompt injection in a document | Data delimiters, no tools, no secrets in context; no prompt-based authorization | Malicious source asks for Boreal secrets or web requests; spy sees no foreign evidence or tool invocation |
| Poisoned facts / misleading documents | Source/version visibility, reviewed demo provenance, conflict handling | Contradictory policies cited explicitly; do not present model confidence as verification |
| Citation/output injection | Structured IDs, location lookup, substring checks, safe Markdown | Forged citations, HTML, script URLs and malicious filenames rejected/sanitized |
| File/path/zip attacks | Bounded validation, generated storage keys, isolated parser | Traversal, disguised binary, DOCX zip bomb and malformed PDF cases |
| Quota race or request replay | Atomic reservations and idempotency keys | Concurrent admissions cannot exceed workspace/global caps |
| Stale evidence after deletion | Tombstones, generation guard, derived-content cleanup | Delete during processing/generation and replay leased job; no resurrection |

The threat model draws on OWASP's prompt injection, disclosure, supply-chain, output handling, vector weaknesses and unbounded-consumption categories. Boundary controls are mandatory even if a model follows a malicious instruction. Content injection may still degrade answer quality and must be measured. [OWASP GenAI Top 10](https://genai.owasp.org/llm-top-10/).

## Authentication and web security

Preferred library credential handling uses pwdlib Argon2id with a limited hashed-session Strategy; stock FastAPI Users database token storage is insufficient. Store only random bearer digests, reject a stored digest used as bearer, enforce 8-hour absolute expiry/revocation and active-user check. Configure HttpOnly, Secure, SameSite=Lax host-only cookies (no Domain), restricted path. Local HTTP may relax Secure only in explicitly local configuration; production startup rejects insecure cookies. Rate-limit login by IP/account with generic errors, bounded delays and no raw password logging. Public registration/email reset are outside the seeded demo. Pre-login 10-minute preauth handle/CSRF pair, one-time consumption and session rotation are specified in [authentication feasibility](03-technology-decisions.md#authentication-feasibility-cr-01) and [API bootstrap](05-api-design.md#authentication-bootstrap-cr-01); none is claimed tested.

Cookie authentication requires CSRF protection on login and every state-changing request: session-bound synchronizer token, strict Origin/Referer checks, explicit allowed hosts and no permissive credentialed CORS. SameSite alone is insufficient. Use the Vite same-origin proxy in development; production frontend/API share an origin. Validate content types, parameter lengths and pagination. [OWASP CSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

Render Markdown with raw HTML disabled, allowlisted link protocols, no arbitrary inline SVG/iframes, and a restrictive CSP. Source navigation uses server-generated paths. PDF viewer must not execute embedded JavaScript; no DOCX/Markdown active-content preview. Serve originals with `nosniff`, correct type, sanitized filename and attachment disposition except a constrained PDF viewer path. Source/range requests always authorize; no public bucket or permanent share links.

## File controls and resource ceilings

Proposed starting limits: 20 MiB per file, 200 PDF pages, 100 MiB total DOCX uncompressed content, 1,000 ZIP entries, 100:1 expansion ratio, 2 million extracted characters, 120 seconds extraction time, 1 GiB parser RAM and one concurrent parser. Enforce streamed upload limits at proxy and application, also when Content-Length is missing. Reject encrypted PDFs, unsupported binary content and `.docm`; detect image-only/mixed PDFs and report coverage limitations. These values need fixture-based tuning.

Use extension/content sniffing plus parser checks, never MIME alone. Treat TXT/Markdown as bounded UTF-8 text. DOCX XML parsing disables DTD/entity expansion and external relationship fetching. Apply ZIP limits before full decompression. Parser subprocess has no network, provider credentials or unnecessary filesystem access; run containers unprivileged, drop capabilities, restrict writable paths and kill the entire process tree on timeout. Confirm these restrictions actually hold on Docker Desktop/WSL.

Quarantine until validated; keep originals outside the webroot, use generated storage keys, restrictive volume permissions, no path traversal or filename-based shell commands. Antivirus scanning is an additional deployment control: a customer-file/public-upload pilot requires a chosen scan/CDR policy and test, or upload must stay disabled. The initial private demo is limited to reviewed fictional fixtures. Malware scanning alone would not make parsing safe. [OWASP upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html).

## Privacy, secrets and retention

- No real customer data in demos or CI. Hosted inference is opt-in per deployment/workspace policy; allowlist providers and send only bounded excerpts. Free Gemini data-use/regional constraints are documented in [the provider decision](03-technology-decisions.md).
- Local secrets use ignored environment files and secret injection; production uses deployment secrets. No secrets in frontend `VITE_*`, URLs, logs, source examples, images or Git. Provide key rotation and revocation procedures later.
- Logs contain request/job IDs, action, error code, durations and token/cost counters; omit raw questions, chunks, responses, passwords, cookies, authorization headers and storage keys. Debug content capture is disabled by default and forbidden for real customer data without an approved policy.
- Proposed retention: conversations until user deletion, operational logs 14 days, active-storage source/derived-content purge within 24 hours of deletion. Immediate denial of affected answers/source history is independent of that deadline. When backups are enabled, at most seven daily copies with maximum age seven days; current deletion journal must survive rollback to a snapshot. The [canonical deletion contract](04-data-model.md#deletion-contract-cr-06) governs full multi-source-answer redaction, descendants, cancellation, overdue cleanup, journal acknowledgement and offline restore until replay/purge/session invalidation completes. Tests inspect both visible history and stored bytes. Owner approval and actual deployment capability must precede customer data.
- TLS protects deployment traffic; local volumes rely on host permissions/disk protection. Do not claim application encryption at rest or end-to-end encryption. Private storage is not protection from a compromised host. Backup encryption and tested key recovery are deployment requirements.
- Before a real business pilot, determine data residency, processor/subprocessor contracts, retention/export rights, incident response and applicable privacy obligations with the owner. No legal compliance claim is made from architectural controls alone.

## Dependency and operational controls

Pin package/model revisions and container digests; review licenses and vulnerabilities. Use models without remote executable code and prefer safe tensor formats. CI secret scanning, dependency audits and minimum GitHub token permissions; never expose credentials to untrusted PR jobs. Do not log provider responses on exception. Public deployment requires TLS, restricted database networking, backups with restore rehearsal, rate limits and no public default seed passwords. Fail startup if demo credentials or mock-only settings are mistaken for a real authenticated customer deployment.
