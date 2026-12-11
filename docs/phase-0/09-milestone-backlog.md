# Evidoc — Milestone backlog and approval gates

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


P2.2b implementation status (2026-12-11). The user approved P2.2a locally and authorized the bounded PDF/DOCX source profile. [Current format and provenance contract](../binary-sources.md) defines enforced Linux parser isolation, version-bound text/page/structure coordinates, source coverage and derived lifecycle. [Current extraction contract](../extraction.md) retains the approved TXT/Markdown profile. The historical proposals below remain future requirements where they cover durable workers, OCR, version replacement, chunks, indexing, retrieval, answers or backup replay.


Status: Phase 0 APPROVED WITH CONDITIONS as communicated by the user; Phase 0.1 corrections awaiting independent review. Codex is the sole implementation agent; ChatGPT provides independent review. Sizes are relative: S is a narrow coherent change, M spans several components, L needs coordinated integration and review. They are not calendar commitments. Dependencies denote technical prerequisites; they never grant permission to start a later milestone. P1.1 is not authorized by this correction request.

The user authorizes each milestone after independent review as appropriate. Never claim ChatGPT approval unless the user communicates it. At every milestone: update durable project history, report actual validations, commit locally from Phase 1 onward, and stop with `AWAITING REVIEW`. Never push, create a remote repository or change visibility without explicit approval. The environment's read-only `.git` placeholder may need resolution before Phase 1 initialization; do not modify it during Phase 0.

| Milestone | Size | Depends on | Completion criteria and required validation |
| --- | --- | --- | --- |
| P0 — specification / P0.1 corrections | M / S | Master brief / independent review | Ten linked specifications; CR-01–CR-07 correction matrix, consistency and scope checks; no implementation; review pending |
| P1.1 — reproducible foundation | S | P0.1 acceptance + explicit user authorization | Runnable backend/frontend shells, Compose Postgres, locks, minimal migration baseline and role-safe health, config validation, initial CI, future AGENTS.md; concrete acceptance below; no identity/worker/models |
| P1.A — authentication feasibility | S | P1.1 acceptance + separate authorization | One-user library/hashed-token/CSRF proof against real Postgres, async identity→sync protected read; one-day limit, exact checks in technology record; failed/not-run required cases block P1.2; report before fallback adoption |
| P1.2 — identity and tenant foundation | M | P1.A pass/acceptance + explicit authorization | Users/memberships/session migrations, runtime roles and RLS, two fictional organizations, login/workspace/logout UI; real-role isolation, revocation, role and CSRF checks; no public registration; any isolation failure blocks acceptance |
| P1.3 — inference and operational contracts | S | P1.2 approval | Deterministic mock, minimal generator/embedding interfaces, bounded config and redacted request IDs; no-network and invalid-config tests; SQL usage reservations and real-provider adapters deferred to P3.2 where first needed |
| P2.1 — safe source lifecycle | M | P1.3 approval | Upload, quarantine, private originals, versions, Postgres worker leases, errors, dedup/delete/retry; upload/status UI; restart, malformed-file, duplicate and deletion-race integration tests |
| P2.2 — text extraction and indexing | M | P2.1 approval, embedding choice | PDF/TXT/Markdown spans, chunking, local multilingual embeddings and EN/FR/simple indexes; atomic staging/publication; provenance/token-boundary and scanned-file tests; real-model resource check |
| P2.3 — DOCX and controlled updates | S | P2.2 approval | DOCX heading/table coordinates, supersession/replace/reprocess, old-source visibility rules; fixtures, zip bounds, failed-replacement and no-resurrection tests |
| P3.1 — retrieval comparison | M | P2.3 approval | Review at least 30 cases and freeze family-grouped holdout manifest before any K/S/H tuning; development-only comparisons, ACL/budget checks, real embeddings, Recall/MRR and category/family counts; freeze chosen config/gates before held-out scoring |
| P3.2 — grounded answers and source UI | M | P3.1 approval, measured/enabled real provider | Generator plus mock, atomic workspace/global usage reservations and idempotency, bounded multi-turn chat, structured claims/citations, abstention/conflict and source navigation; development-only prompt tuning/final config freeze; quota races, provider faults, injection/revocation and canonical deletion tests including multi-source history |
| P3.3 — integrated slice and evidence report | M | P3.2 approval | At least 30 reviewed cases, single frozen held-out run, separate structural citation vs human support results, category/language counts and small-sample uncertainty; full login→upload→status→ask→citation→abstain→second-org-denial E2E and actual performance/memory report |
| P3.4 — early portfolio package (proposed addition) | S | P3.3 approval | Reproduction guide, 5-minute fictional demo script, screenshots/recording instructions, architecture narrative and honest measured case study; second clean-start rehearsal; no hosting/publication required |
| P4.1 — professional document/source workflows | M | P3.4 approval | Responsive design system, accessible library/status/filtering and source panel; keyboard/manual review, component checks and targeted E2E |
| P4.2 — history, settings and usage | M | P4.1 approval | Conversation navigation, clear version/failed/deleted states, owner settings and usage dashboard; privacy/permission/E2E and accessibility checks |
| P5.1 — adversarial security and reliability | M | P4.2 approval | Broader route/role attacks, parser bounds, injection/failure suite and audits; first enabled backup workflow includes newer independent deletion-journal replay, session invalidation and offline fail-closed restore rehearsal; unresolved isolation/deletion defects block acceptance |
| P5.2 — expanded evaluation | M | P5.1 approval | At least 80 reviewed cases with family separation; fresh holdout vs exposed Phase 3 regression scores reported separately; category/language/family counts, uncertainty, human support vs structural validity, cost/latency and honest error analysis |
| P6.x — selective experiments | S–M each | P5.2 approval and measured need | One hypothesis per milestone: reranking, chunking changes, OCR, query expansion, multilingual depth or observability tooling; paired evaluation and explicit keep/reject decision |
| P7.1 — deployment preparation | M | P5.2 approval; P6 optional | Approved hosting/budget/license/name decisions; deployment config, TLS/secret/retention plan, restricted demo accounts, restore and rollback; local rehearsal, no paid provisioning without explicit approval |
| P7.2 — release and portfolio delivery | M | P7.1 approval plus explicit deploy authority | Hosted release if authorized, otherwise reproducible deployment artifact; smoke/security checks, final measurements, demo guide and case study; public repository/push/visibility are separate explicit authorizations |

## Smallest credible stopping point

Complete P1.1–P3.4. This supplies a locally reproducible, real-inference demo with two workspaces, four document formats, controlled updates, citations/abstention and a 30-question comparative report. Security essentials are already prerequisites; the early portfolio route cannot defer them to Phase 5. It can stop before the polished dashboard, 80-case study, advanced features and hosting. Skipping the minimal source UI, auth checks or evaluation would undermine the evidence-first claim.

The recommended next eligible implementation increment is **P1.1 only**, after explicit authorization and correction acceptance, followed by its report/review. No implementation has started. Each milestone demonstrates the artifact in its completion column; split further for review if scope grows. Do not add future schema/services early. The extra P1.A gate resolves a concrete authentication uncertainty, not a general research phase. Separate P6 generalization collection described in the evaluation plan is required before broad cross-corpus quality claims, not before the Phase 3 demo.

## Proposed P1.1 acceptance criteria (CR-04/CR-05)

1. Fresh WSL2/Linux checkout follows documented environment/example configuration and starts the database plus API/frontend shells; an explicit mock-only/default-no-inference setting makes no network model calls. No auth UI or security-complete product claim.
2. Pin core compatible versions in Python/npm locks and container digest; run API health/config tests, lint/type checks, frontend type/build and database readiness/migration smoke. Health returns no internal credentials or detailed errors; invalid/missing configuration fails clearly. Record commands and actual pass/fail/skipped/not-run results.
3. Alembic baseline creates only the minimum needed schema/revision, not the full conceptual model. API connects with a non-owner restricted role for readiness; migrator/owner credentials are not in API settings. No worker, Redis, embedding/LLM download, cloud setup, account registration or production RLS/auth claim. Full tenant-role tests belong to P1.2.
4. Minimal CI workflow runs the same core checks with least permissions and mocked/no inference. Run checks locally; if no remote exists, report GitHub execution not-run, not green. No push or repository creation is authorized implicitly.
5. Create roadmap, ADR index, changelog, report locations and root AGENTS.md only after P1.1 authorization. Codex guidance includes architecture/conventions, coding standards, security invariants, required tests, documentation expectations, phase checkpoints, no secrets/paid cloud/push/destructive operations without applicable authorization, current phase and document pointers. Respect applicable existing agent instructions; do not overwrite them blindly.
6. Review diff/secret scan, create local milestone commit if Git initialization/metadata permissions permit, provide reproduction steps and PHASE REPORT. If protected metadata blocks it, report the blocker and resolve it explicitly; never remove protected metadata or claim a commit. Stop for review before P1.A/P1.2.

## Durable history and continuity

In P1.1, after authorization, create roadmap, architecture decision log, changelog, report folders, and a concise root `AGENTS.md` with the Codex guidance/acceptance scope above. Refresh at each milestone. Codex is the sole coding/implementation agent; ChatGPT independently reviews, and the user owns decisions and phase authorization. No delegation is planned or authorized. The master prompt was absent during inspection; restoring its canonical attached contents must be explicitly included in a future authorized documentation change. Phase 0.1 must not create/modify `docs/MASTER_PROMPT.md` or create root guidance.

Create local commits with clear milestone/checkpoint messages only from Phase 1, after reviewing the staged diff for secrets. If protected Git metadata prevents a commit, report that exact environmental limitation and seek an authorized resolution rather than claiming a commit happened.

## Mandatory implementation report format

Use this exact structure for every implementation milestone:

**PHASE REPORT — EVIDOC**

1. Phase identifier and objective.
2. Implemented features.
3. Architecture decisions and justification.
4. Files created or modified.
5. Database/API changes.
6. Tests executed, with commands and actual results.
7. Performance or AI evaluation results, if applicable.
8. Security checks and remaining risks.
9. Known bugs, limitations, and technical debt.
10. Reproduction steps for user verification.
11. Proposed next milestone.
12. Approval status: AWAITING REVIEW.

Report passing, failing, skipped and not-run tests separately. Provide a concise pasteable independent-review summary with the proposed decision and material limitations. A draft design or mocked test is never a real-model benchmark. A Phase 0 documentation report is included in [risks and decisions](10-risks-and-decisions.md); it does not claim implementation completion.


## Explicit authorized extraction increment

P2.2a is approved locally. P2.2b supports bounded PDF and DOCX with exact source binding and derived deletion after the isolation gate. A proposed future chunking/indexing increment requires independent review and explicit authorization. Historical P2.2/P2.3 bundling provides no further implementation authority.
