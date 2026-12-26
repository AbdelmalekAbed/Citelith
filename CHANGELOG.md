# Changelog

## Unreleased

- Split documents into passages of whole sentences, about 400 characters long, instead of fixed windows of 1,000 characters. A heading stays with its text, including the short headings of a CV, and very short lines join a neighbour. This works for TXT, Markdown, PDF and DOCX. [Rules](docs/indexing.md#passages) · [Evaluation](evals/step2_passages/README.md)
- Existing documents need re-indexing. The app shows **Needs re-indexing** and an Owner or Admin can re-index all loaded documents with one button. Search leaves them out until then. Originals and extracted text do not change.
- Migrations `0012_passage_profile` and `0013_passage_headings` are required. Back up first: re-indexing deletes each earlier index. [Upgrade](docs/setup.md#upgrading-to-0013-passages)
- Raise the limit from 1,536 to 2,100 passages per document. The size limits for documents and stored text are unchanged.
- Show passages of up to 600 characters in full on result cards.
- Fix the question and results disappearing whenever the browser window lost and regained focus. They are now removed only if a listed document changed or access cannot be confirmed.
- The embedding model, ranking, fusion and keyword language are unchanged. Add 88 backend unit, 10 backend integration and 27 frontend tests. Adjust earlier tests that expected fixed windows, and two browser samples.
- Show why each search result was returned. Cards centre their excerpt on the matching words, and the source preview opens on the first one. Only those words are marked, and a thin bar shows the lines of the retrieved passage. A result without a marked word says so and asks the reader to check its relevance. [Rules](docs/retrieval.md#highlighting)
- Ignore case, accents and dash variants when highlighting and in **Find in passage**. English word endings match keyword search, so `payments` marks `payment`.
- Ranking, passages, the API and the database are unchanged. Add 59 frontend tests, for 236 in total. Four earlier frontend tests and two browser tests were adjusted, because a mark is now a word and not the whole passage.
- Accept Ubuntu's libexpat1 `2.7.4-1ubuntu0.6` (CVE-2026-154165) and later 2.7.4 security revisions for PDF and DOCX extraction. The exact pin had refused every new extraction since the Ubuntu update. The parser must now match the package checksum and reproduce fixed samples in its sandbox. Older revisions are refused. [Rules](docs/binary-sources.md#binary-profile-compatibility-0011_binary_profiles)
- Explain a refused parser in the interface instead of suggesting a retry that cannot work.
- Profile identities, the database schema and extracted documents are unchanged. Add 37 backend unit, 1 backend integration and 3 frontend tests.
- Accept PDFs that start with blank lines or a byte order mark, or that lost only their end marker, as some websites send them. Other structural damage is still refused, and the stored original keeps its exact bytes. [Rules](docs/binary-sources.md#supported-originals-and-coverage)
- Refuse a PDF whose last saved revision is cut off. The parser used to return the text of the previous revision without a warning.
- Run the portable checks on every push to `main`.
- Let `scripts/check_secrets.py` run on a clean clone and accept the public copyright holder's name.
- Reorder the [setup guide](docs/setup.md) for a fresh installation. Replace expired milestone instructions in `AGENTS.md`.
- Correct outdated verification and publication statements. Pass the complete local release command on `979763a`. Application code is unchanged.

## 0.1.0 — 2026-12-24

- Introduce Citelith branding, matching logo and favicon, API title and package identities.
- Add MIT licensing, third-party inventory and [publication notes](docs/publication-notes.md).
- Extend existing branding checks. Preserve runtime identifiers, external versions and historical evaluation artifacts.
- Add a payment terms walkthrough with six unedited [screenshots](docs/portfolio/demo.md) of the current interface.
- Run three recovery tests with the active Python interpreter instead of a fixed `.venv` path. Application code is unchanged.
- Pass the complete local release command with 824 unique cases on 23 December 2026.
- Clarify commit messages without changing files, authorship, dates or order. The [revision map](docs/publication-notes.md#revision-map) lists the current IDs.
- Pass the hosted portable checks on `84c74cd` in [run 51472404669](https://github.com/AbdelmalekAbed/Citelith/actions/runs/51472404669). Add the workflow badge to the README.

## P3.3b — lexical retrieval correction (2026-12-16)

- Lexical query profile `english-coverage-ts_rank_cd32` v2.0.0. Strict `plainto_tsquery` matches keep their exact v1 order and scores, first. Chunks matching any other distinct normalized query lexeme follow, ranked by matched-lexeme count, then `ts_rank_cd32`, then stable identifiers. Raw query text stays a bound parameter. The index identity is unchanged, with no migration and no reindex.
- Add 17 real-PostgreSQL lexical coverage tests outside the reviewed 67-case gate, a development-only candidate runner pinned to checkpoint `3da7068`, SQL equality and query-plan capture, and a baseline comparison.
- Development Q01–Q40: Lexical Recall@5 .031 → .625, MRR@5 .031 → .609. Semantic is unchanged. Hybrid Recall@5 and complete coverage are unchanged and its MRR@5 rises from .594 to .635. Lexical p50 rises from 86 to 310 ms. [Report](docs/reports/P3.3b-lexical-correction-report.md)

## P3.2-E — final held-out evaluation (2026-12-16)

- Add a separate held-out runner (`heldout.py`) that reuses the frozen benchmark helpers. It adds v2 manifest pinning, Q68 and selection gates, and exclusive fsynced intent and result journals.
- Add an offline reporter with development comparison, direction slices, ranking-equality analysis, per-question outcomes and eight SVGs, plus 14 synthetic-fixture tests.
- Record the single held-out run (120 quality requests, all successful) and its [report](docs/reports/P3.2-E-held-out-report.md). Frozen v1/v2 files, development results, application code and the main database are unchanged.

## P3.2-E — development retrieval evaluation (2026-12-16)

- Freeze 30 fictional documents and 80 bilingual questions, validate production provenance and provide a standalone [annotation review](evals/p3_2_e/annotation-review.md).
- Add a guarded development-only runner, deterministic evidence-group metrics, 18 checks, paired cluster estimates, performance logs, six SVGs and [case analysis](evals/p3_2_e/error-analysis.md).
- Preserve the P3.1-E product and prior experiments. Keep the held-out questions unexecuted pending review.

## P3.1-E — evidence discovery (2026-12-16)

- Add natural-language Semantic discovery with ranked, expandable passages, temporary comparison and keyboard focus on the authorized source preview.
- Verify canonical content and digest at delivery and citation opening. Conceal results after known access loss.
- Preserve standalone Lexical, Semantic and Hybrid search. Keep generated QA experimental and disabled. [Local workflow](docs/retrieval.md#evidence-discovery)

## P3.1-R2 — final local generator experiment (2026-12-12)

- Pin the single 4B GGUF, support its non-thinking template and measure direct generation with local CPU isolation.
- Record both complete exposed regression runs and the failed partial-evidence gate. Preserve the existing retrieval product and stop before a fresh run or generated QA integration. [Report](docs/reports/P3.1-R2-local-generation-report.md)

## P3.1-R — grounding recovery (2026-12-12)

- Added offline evidence-selection and atomic writing trials, request-scoped exact range checks and a separate CPU-only multilingual NLI process.
- Recorded the original failure regressions, development calibration, frozen recovery evaluation, real E5 contention and model interruption measurements. P3.1-R remains blocked before QA serving. [Recovery report](docs/reports/P3.1-R-grounding-recovery-report.md)

## P3.1 — offline generation gate (2026-12-12)

- Evaluated two pinned CPU models through the local pipe-only, seccomp-sealed probe and checked structured output, exact quotes, token bounds, interruption and real E5 contention.
- Preserved the bilingual fictional evidence and all observed failures. Both models falsely reported an inspection fee with an exact quotation. P3.1 is blocked before the QA API and browser work. [Report](docs/reports/P3.1-evidence-grounded-rag-report.md)

## P2.3b.2 — final held-out evaluation v2 (2026-12-12)

- Ran the authorized 24-question comparison once through the authenticated retrieval API with the immutable v2 labels and selected configuration.
- Recorded all 72 successful outcomes, paired relevance and unsupported behavior, timings and fixture cleanup. Recommended Semantic for separately authorized P3.1 review. [Final evaluation](docs/reports/P2.3b.2-final-evaluation-report.md)

## P2.3b.2 — annotation revision v2 (2026-12-12)

- Closed the requested source-consistency issues and reviewed the remaining questions across all eight fictional families.
- Froze 48 revised questions and their exact source locators alongside the preserved v1 benchmark. The self-contained review includes all 24 original texts and the 16 unsupported rationales. [Annotation checkpoint](evals/p2_3b_2/comparative/annotation-review-v2.md)

## P2.3b.2 — lexical recovery and exact local passage search (2026-12-12)

- Recovered broad lexical searches with scoped parent sets and preserved ranking and provenance. Added restricted-role before/after measurements and an exact near-limit regression.
- Added private interactive query IPC for the single pinned CPU model, exact workspace cosine retrieval with subwindow provenance, RRF and explicit browser search modes.
- Froze a new 48-question bilingual annotation set and recorded exposed historical, development-only and live contention comparisons. Fresh held-out approval is pending. [Evidence and annotation handoff](evals/p2_3b_2/comparative/README.md)

## P2.3b.1 — durable local embedding jobs (2026-12-12)

- Added PostgreSQL embedding jobs with bounded claims, leases, cancellation and explicit retry. The dedicated local worker uses a reusable isolated CPU model process.
- Added complete source-bound vector publication, readonly status, progress controls and offline vector redaction before lexical chunk cleanup.
- Added exact queue and real-model gates, real process interruption tests and an integrated resource probe. [Implementation report](docs/reports/P2.3b.1-durable-worker-report.md)

## P2.3b — feasibility checkpoint (2026-12-12)

- Added reproducible CPU-only model and tokenizer provisioning with binary wheel hashes and a standalone offline probe.
- Verified masked pooling, 384-dimensional normalization, asymmetric prefixes, repeatability and split coverage on fictional input.
- Stopped at the lifecycle gate after measuring near-limit indexing above the current synchronous request envelope. Recorded the blocked decision and durable processing proposal. [P2.3b report](docs/reports/P2.3b-semantic-hybrid-report.md)

## P2.3a — deterministic chunking and lexical retrieval (2026-12-11)

- Added exact immutable extraction-bound chunk publication, migration0007, forced RLS, restricted-role enforcement, resource limits, explicit retry/recovery and chunk/vector redaction in existing offline maintenance.
- Added bounded CSRF workspace search using PostgreSQL English/plain/ts_rank_cd32, intentional indexing and inert ranked-source UI with existing source inspection and authority-loss concealment.
- Compared two strategies on frozen development families and evaluated40 independently labeled fictional queries across four formats. Held-out answerable metrics0.75, no-answer empty4/4; small synthetic quality and unreviewed labels remain limits. No dependency changes, embeddings, hybrid, inference or RAG. Evidence and final regression counts: [report](docs/reports/P2.3a-chunking-lexical-report.md).

## P2.2b — secure PDF/DOCX extraction (2026-12-11)

- Approved local P2.2a baseline retained, including the subsequently authorized upload-picker fix.
- Added mandatory Linux seccomp parser isolation with bounded CPU, memory, deadlines and pipe traffic. Added one reviewed pinned PDF dependency and a narrow bounded DOCX ZIP/XML profile.
- Extended private 2 MiB originals, immutable format-aware runs and compact PDF/DOCX locators in migration0006. Existing RLS, atomic publication, explicit retries, immediate derived denial and offline redaction apply.
- Added format-specific inert preview, safe coverage errors, real PostgreSQL/Chrome tests and an exact-case integration gate. PASS recommended, awaiting independent review.398 backend (289 real PostgreSQL),90 frontend and20 actual Chrome cases pass with0 skipped. All six gates pass, main0006/roles/RLS and HTTP200 checks pass. Removed recorded fixture DB/private identity state and11 generated blobs; fixture ports closed. Existing main user content and normal development services retained. Linux/runtime patch and format coverage limits remain in the report.

## Post-P2.2a local fix — upload file selection lost on focus recheck (2026-12-11)

- Fixed: choosing a TXT/Markdown file did nothing because the native file picker returning focus triggered a session recheck that reset the session view; App then unmounted Documents and the selected file was lost (the 30-second poll also remounted it via an unconditional workspace refresh).
- SessionClient focus rechecks now run in the background like poll, an unchanged state is not republished, and successful focus/poll rechecks signal a new quiet workspace reauthorization that fetches fresh list/detail and republishes only on actual change. 401/failure concealment, cross-tab session hints, revocation/archive/role-change detection and server authorization are unchanged.
- Added 3 mock-HTTP App tests (file kept across focus recheck while workspace detail is still re-requested; ended session still conceals; revoked workspace still removed). First test confirmed failing against the previous code. Results: 87 frontend passed (84 + 3), typecheck/build PASS, 17 actual Chrome passed (6 auth/4 workspace/4 documents/3 extraction, including focus-driven grant/revoke/archive and cross-tab logout journeys) with zero skips, secrets/docs checks PASS; disposable test DB and 8 fixture blobs removed. Backend unchanged and not rerun. No dependency, backend, migration or authorization-scope change.

## P2.2a — deterministic TXT/Markdown provenance and derived lifecycle (2026-12-11)

- Recorded P2.1 local approval and completed mandatory actual-source review before production changes. Added explicit bounded extraction with a fixed strict UTF-8/BOM/newline/Unicode contract, exact-buffer checksum verification and distinct code-point/byte/line provenance.
- Added migration0005 immutable profile runs/compact text spans, composite tenant-parent-generation FKs, forced RLS/column grants, numeric-only capacity guard and scoped writer source-health invalidation. No new dependency, role login, worker or runtime maintenance credential.
- Added claim-before-CPU/final authorized atomic publication, explicit max3 same-intent retries, interrupted-process/request-cancellation recovery and derived resource limits. Extended immediate parent deletion denial and offline text/array/hash redaction before original purge, with safe retry after revocation/faults.
- Added minimal intent/status/bounded text-node preview, source line numbers/server cursors and scoped UUID-only recovery with existing SessionClient/CSRF. Passed349 backend (268 actual PostgreSQL),84 frontend and17 actual Chrome, zero skips; retained all original270/70 identities and unchanged14 Chrome source cases. Dedicated9/60/65/80/54 gates, strict quality checks, main0005/roles/HTTP and guarded fixture cleanup pass. One anonymous main preauth row retained. Optional legacy restart probe was denied Docker access and cleaned; no new restart proof claimed. PASS recommended, awaiting review.
- Preserved original deletion-recovery test semantics by narrowing its fault injection to the original post-unlink version update; exact OpenAPI expectation includes the two newly authorized route patterns. Original browser journeys remain unchanged. PDF/DOCX/OCR/chunks/embeddings/retrieval/RAG/deployment/push remain outside scope.

## P2.1 — secure private document foundation, awaiting review (2026-12-11)

- Recorded P1.3b local approval, reviewed canonical specifications and actual tenant security source before production changes.
- Added migration0004 logical documents/immutable version identities/operation keys, composite workspace-parent FKs, forced RLS, column grants and scoped non-owner deletion/cleanup helper boundaries.
- Added bounded strict UTF-8 TXT/Markdown upload, original metadata/list/detail/attachment/delete APIs, private generated-key0700/0600 storage, incremental checksum/quota/symlink defenses and explicit receiving/publication crash boundaries.
- Added immediate tombstones and bounded offline purge/orphan/missing-blob reconciliation with safe repeated cleanup after revocation; manual24h target, no scheduler/production SLA/backup guarantee.
- Integrated small selected-workspace documents UI, safe original download and confirmed deletion; existing session/CSRF/lock owner reused, original bytes preserved, ambiguous document writes retry only explicitly under retained keys.
- Passed270 backend (214 actual PostgreSQL),70 mock-HTTP frontend cases and14 actual Chrome journeys, preserving original179/51/10, zero skips. Dedicated80 essential-name gate and quality/audits PASS. Removed disposable DB/private browser credentials/five blobs; main tables/storage empty. Manual operational limits and unexecuted production gates remain explicit in the P2.1 report.
- No extraction/PDF/DOCX/worker/model/embedding/RAG, dependency upgrade, main seed/reset, host permission/Docker/volume operation, deployment or push.


## P1.3b — workspace frontend/browser integration, awaiting review (2026-12-01)

- Recorded P1.3a approval and completed mandatory source security review before UI changes; no backend contract, grant, migration or dependency changes.
- Added responsive actual workspace list/pagination, empty/create/select/switch, verified refresh and generic revoked/network states. Reused session locks/CSRF/cross-tab invalidation; concealed stale protected snapshots.
- Added identity-bound UUID-only fragment preferences and same-key creation recovery across explicit retries/refresh, duplicate guard and acknowledged separate intent. Fixed same-document selector revalidation; malformed response data fails generically.
- Passed all179 backend,51 frontend and10 actual Chrome journeys (original6 +new4), zero skips/flaky/retries. Type/lint/build/audits and secret/docs checks pass. Added exact-count browser runner and guarded secondary-account/member/archive fixtures; no production admin endpoints.
- Removed recorded test DB/private credentials, verified main data remains empty. Local checkpoint only; no browser downloads, paid services, Docker/volume changes, main reset/seed, documents/RAG/deployment or push.

## P1.3a — secure workspace foundation, awaiting review (2026-12-01)

- Recorded P1.2b approval/P1.3a scope and pre-implementation permissions plan. Added migration0003 UUID workspaces/memberships, lifecycle/role/FK constraints, forced RLS, narrow non-owner NOLOGIN boolean helper and deferred atomic/last-owner invariants.
- Added create/list/detail APIs with validated Actor, CSRF, actor-scoped idempotency, cursor pagination, fresh membership authorization and generic errors. No tenant administration UI, documents or inference.
- Added transaction-local app context and explicit business pool cleanup/invalidation, with actual cancellation, committed contamination and pool-size-one evidence. Documented controlled arbitrary-SQL GUC forgery limit rather than claiming unforgeable context.
- Passed 179 backend tests (all108 baseline +65 actual tenant +6 gate-unit), unchanged28 frontend and six actual Chrome auth cases, zero skips; strict typing/lint/build and real main role/RLS/HTTP checks. Fixed archived discovery filtering before main migration; no policy weakening.
- Added fail-closed tenant CI, current security/API/setup/review docs and sanitized results. Removed only recorded disposable DB/private state; no main users/workspaces seeded, Docker/permission/volume operation, paid service, deployment, remote/push or later milestone.

## P1.2b — frontend authentication and real-browser proof (2026-12-01)

- Recorded user approval of P1.2a and bounded P1.2b authorization; audited critical backend modules/grants before frontend changes.
- Added responsive accessible login/session/logout UI, in-memory typed controller, Web Locks/BroadcastChannel invalidation, stale-CSRF recovery and explicit handling of ambiguous network results; no automatic replay or token persistence.
- Fixed invalid HttpOnly-cookie recovery on confirmed 401 and added three real-DB cases. Guarded CLI accepts only the recorded disposable DB in test mode; positive interactive PTY creation tested without main accounts.
- Passed 108 backend tests, 28 frontend unit/component tests and six real Chrome journeys against isolated PostgreSQL, zero skips. Typing/lint/format/build, main privilege/readiness and secret/docs checks pass. Added minimal exact Playwright package using installed Chrome, no browser download; updated fail-closed CI and guarded fixture cleanup.
- Added current client/security/browser/setup/review documentation and sanitized evidence; inspected screenshots and fixed a StrictMode false-expiry notice. No TLS/deployment/remote CI certification, tenant/RAG, Docker/admin host operation, volume reset, paid service or push.

## P1.2a — integrated authentication, PASS recommended (2026-12-01)

- Adopted the approved SQLAlchemy 2.0.58/FastAPI Users 15.0.5/adapter 7.0.0 baseline through normal locked resolution; preserved starting/Stage A checkpoints and passed the 31-case foundation gate before auth changes.
- Added private Alembic identity entities, restricted identity/NOLOGIN helper roles, narrow validity function and transactional credential invalidation. Existing PostgreSQL/pgvector and business runtime preserved; no tenant schema/RLS.
- Added four auth routes, public manager/Strategy extensions, Argon2id worker bounds, digest-only sessions, preauth/authenticated CSRF, explicit HTTPS/loopback cookie policy, sync Actor revalidation and guarded manual local-user CLI. Fixed and tested the concurrent password-change/hash-upgrade race.
- Passed 104 backend tests (57 integrated real-PostgreSQL auth, nine original DB cases, 38 unit), zero failures/skips; five frontend tests, Ruff, 52-source strict mypy, TypeScript/build and actual HTTP/proxy checks. Added fail-closed 57-case CI gate and six gate tests. Removed only the disposable auth database/private state; main database has zero users.
- Added current API/security/setup/decision/review evidence. Browser/TLS, remote Actions and deployment/tenant readiness remain unproved. No Docker/host access change, volume reset, paid/provider/remote action or P1.2b work.

## P1.A.2 — isolated candidate passes; adoption awaits review (2026-12-01)

- Added an independent pinned experimental project/environment with supported SQLAlchemy 2.0.58/FastAPI Users 15.0.5/adapter 7.0.0. Root dependencies, locks, routes and database configuration remain unchanged.
- Documented/provisioned only disposable restricted-role fixtures. Stage A passed; implemented public Strategy/manager extensions, explicit CSRF/cookie boundaries, atomic credential invalidation and sync validity checks. No production authentication router/UI.
- Final isolated suite: 57 passed, zero failures/skips; original 31 foundation tests and typing passed under both ORM versions. Five frontend tests, TypeScript/build and lint/format passed. Recorded actual seven-sample password and eight-request concurrent-login diagnostics with limits.
- Cleaned and independently verified removal of experiment schema, roles and private state. Added sanitized evidence and P1.A.2 report; recommendation A for review only. No Docker/host access changes, remote/push, IdP, paid service or P1.2.

## P1.A — compatibility assessment stopped; revision required (2026-11-30)

- Recorded P1.1 approval and bounded P1.A authorization. Verified real database readiness and current checkpoint/environment without Docker access.
- Verified upstream wheel hashes, declared dependencies and public strategy/cookie/credential/async-adapter source. Reproduced the official adapter's SQLAlchemy <2.1 conflict against the approved 2.1.8 foundation; a metadata-only 2.0.58 control resolves.
- Stopped before authentication implementation under the user's explicit incompatibility rule. Added isolated diagnostic requirements/provenance and a 17-section feasibility report recommending OPTION B; all authentication security cases remain NOT RUN.
- Repeated existing regressions: 31 backend tests including nine real PostgreSQL cases, five frontend tests, lint/format/mypy, TypeScript/build passed. No production code, schema, root lock, installed dependency or Docker access changes. No P1.2/remote/push.

## P1.1 final verification — PASS recommended, awaiting review (2026-11-13)

- Verified PostgreSQL 18.7/pgvector 0.8.7 over direct TCP, applied/rechecked Alembic head, audited owner/runtime/migrator separation and passed all nine real database tests without skips.
- Verified liveness and actual direct/proxy readiness HTTP 200. Full backend suite: 31 passed, zero failed/skipped; five frontend tests, TypeScript/build, Ruff/format/mypy passed.
- Added manual prepare/verify phases to the existing persistence helper, start-time proof and five saved-state guard tests. Marker survived the user-operated container restart; readiness and all nine database cases passed afterward. Probe cleanup completed, no existing data/volume reset.
- Updated setup/current state/guidance and historical report pointers; added the final evidence report. Docker administration remained user-operated; no remote/push or subsequent milestone.

## P1.1 recovery — database acceptance still blocked (2026-11-13)

- Diagnosed an active native-Linux Docker service with a genuine root:docker socket permission blocker; no system access changes performed.
- Distinguished the sandbox-only Git placeholder from the writable host checkout; initialized normal local Git through sanctioned host execution for a checked local checkpoint.
- Added a dedicated CI integration job and fail-closed nine-test/zero-skip gate, with six gate tests. Expanded existing real-DB ownership assertions to application-schema ownership and effective CREATE privileges.
- Repeated checks: 17 backend tests passed, nine database tests skipped; Python lint/format/mypy, five frontend tests, TypeScript/build, live/proxy HTTP and source/configuration checks passed. Actual readiness remains 503; migrations/role/persistence checks remain unverified. Added a recovery report and exact host-action/verification instructions. No subsequent milestone started.

## P1.1 — source prepared, acceptance blocked (2026-11-13)

- Added FastAPI configuration, structured diagnostics/errors, OpenAPI and liveness/readiness foundation with initial pytest contracts.
- Added React/TypeScript/Vite service shell and connectivity-state smoke tests.
- Added PostgreSQL/pgvector Compose bootstrap, restricted role design, minimal Alembic baseline and real DB/restart/connectivity test commands.
- Added Codex guidance, setup documentation, project state, decisions and initial CI definition.
- Registry access recovered; both lock/install workflows passed. Backend: 11 passed, nine real-DB tests skipped, mypy/Ruff passed. Frontend: five tests, typecheck/build and live shell passed. Real API/proxy liveness/outage handling and API process restart passed. Updated TestClient transport to supported HTTPX2. Image/action identities are pinned; Docker blocks database acceptance and protected Git metadata prevents a commit. No acceptance pass claimed or later milestone started.
