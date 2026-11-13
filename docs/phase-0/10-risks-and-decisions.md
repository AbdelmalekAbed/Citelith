# Evidoc — Risks, decisions and Phase 0.1 correction report

Status: Phase 0 APPROVED WITH CONDITIONS, as explicitly communicated by the user; Phase 0.1 corrections AWAITING INDEPENDENT REVIEW. Date: 2026-11-13. The overall architecture/technology direction and milestone structure are conditionally accepted. This is not authorization for P1.1 or confirmation that the corrections have passed review. Codex is the sole implementation agent.

## Decisions requiring owner review

| Decision | Recommendation | Alternative / consequence | Needed by |
| --- | --- | --- | --- |
| Development real LLM | Local Ollama Qwen3 4B Q4_K_M; default tests/development boot in mock mode | Hosted Gemini Flash-Lite free option for eligible private fictional-data development; account quota/privacy/regional constraints apply; no automatic billing or provider fallback | P3.2, local fit check P2.2 |
| Embedding | Pinned multilingual-e5-small, CPU, 384 dimensions | BGE-M3 may improve some tasks but increases RAM/runtime; benchmark before accepting the reindex/migration cost | P2.2 |
| Authentication | Preferred: FastAPI Users + limited hashed-session Strategy, async identity pool and sync business transactions | P1.A must demonstrate compatibility/security; fallback Authlib OIDC with approved IdP (local Keycloak candidate), local hashed sessions and tested revocation propagation; requires separate ADR/authorization | P1.A before P1.2 |
| Hosting | Reproducible Compose deployment first; if hosted, one small paid EU Linux VM, e.g. Hetzner, with proposed 4 GB RAM baseline and CPU embeddings, hosted inference only if separately approved | A free Render preview is temporary; free service/disk/worker constraints do not fit the durable architecture. Managed database/object-store adds cost/ops distribution | P7.1 |
| Repository license | Apache-2.0 for portfolio core; keep customer data/configuration and future customer work separate | MIT is simpler; both permit commercial reuse. Source-available/proprietary retains tighter control but limits open-source reuse. No license file or publication until owner chooses | Before external sharing |
| Evidoc name | Internal working name only; public branding conflict/clearance remains unresolved | No renaming initiated. Resolve potential conflicting public uses and register/domain checks before any commercial branding; availability is not clearance | Before public branding |
| Retention/provider privacy | Fictional corpus only; proposed deletion/log/backup windows in security design | Real business pilot requires approved retention, data processor and region policy | Before customer data |
| Phase transition | Independent review of CR-01–CR-07, then explicit P1.1 authorization | Current correction request authorizes documentation edits only; no implicit implementation approval | After correction acceptance |

Provider capabilities/terms are sourced in [the technology record](03-technology-decisions.md); model memory/performance and real answer quality remain unmeasured. No inference provider has been enabled or finally accepted. Regional eligibility, data-use terms, account quota and any paid-use conditions require revalidation/authorization before actual use. Auth design preference is explicit, but integration compatibility remains unresolved. No credentials are requested for Phase 0.1.

## Hosting and cost envelope

Recommend one Linux VM for an initially hosted fictional demo because API, worker, private storage and Postgres can retain the same Compose topology. Choose a region acceptable to the audience, TLS proxy, private database listener and encrypted off-host backups. A 4 GB host is a starting hypothesis for CPU embedding plus API/database at concurrency one, not a benchmark; confirm memory/disk limits before purchase. A 6 GB local GPU model is not expected to run comfortably on a small CPU-only VM; choose separately approved hosted inference or a measured smaller CPU model. A local recording/reproducible demo remains viable without hosting.

The provider's public cloud page was accessible but did not expose a reliable current plan price in the retrieved content. **Current VM pricing, tax, IPv4, backup, egress, region/account eligibility and availability remain TO VERIFY at P7.1.** Use a provisional planning allowance of €10–20/month for a small VM plus basic backup/storage, explicitly not a vendor quote; inference/domain/taxes may be additional. Owner must approve the actual itemized quote and hard budget before any billable resource is created. [Hetzner cloud](https://www.hetzner.com/cloud/).

Render free services lack persistent disks and free Postgres expires after 30 days; this rules out treating the free plan as permanent durable hosting. Free workers are also outside its listed free service types. A later paid Render configuration is viable but requires a new itemized cost/memory plan. [Render free limitations](https://render.com/docs/free). No free cloud service is a guaranteed production entitlement.

Hidden costs: model downloads/cache, re-embedding CPU time, duplicate source versions, parser attack handling, antivirus, backup retention, logs, provider reasoning/retries, CI artifact storage/minutes, public demo abuse, email recovery and owner review time. Quotas are enforced inside Evidoc even when a provider advertises a free allowance. No paid service, domain or API has been purchased/configured.

## License and name follow-up

Apache-2.0 permits commercial distribution and includes a patent license while reserving trademark rights; its redistribution/notice conditions still apply. MIT also permits commercial reuse with its notice condition. Neither prevents competitors using licensed public code. The owner's choice should match the intended business model; this is a project recommendation, not a clearance opinion. Check the dependency/model/data license inventory before release and choose a separate explicit license for original demo documents if appropriate. [Apache-2.0 text](https://www.apache.org/licenses/LICENSE-2.0), [MIT text](https://opensource.org/license/mit).

Before public commercial branding:

1. Search exact and confusingly similar names in software/document-AI businesses, package registries and relevant product directories; record dated results.
2. Check domains (for example `.com`, `.ai`, `.io`, `.fr`, `.tn`) through registrar/registry/RDAP tools; record current availability and renewal prices, not only first-year prices. No domain availability is claimed here. [ICANN RDAP](https://www.icann.org/rdap).
3. Search WIPO's Global Brand Database and relevant national/regional registers (France/INPI, EU/EUIPO, Tunisia/INNORPI); review relevant goods/services classes and similar marks with qualified advice if commercial launch proceeds. The WIPO database is a starting search tool, not exhaustive clearance. [WIPO database](https://www.wipo.int/en/web/global-brand-database).
4. Owner decides whether to rename, reserve domain/handles and pursue registration. Obtain explicit authorization for any purchase or filing. Keep evidence of results and ownership; never state that this Phase 0 cleared the name.

## Risk register

| Risk | Likelihood / impact | Mitigation and trigger |
| --- | --- | --- |
| Application-scoped query omitted somewhere | Medium / critical | Composite tenant FKs, RLS, runtime-role tests across source/citation/job/history paths; any leak blocks acceptance |
| Valid-looking citation does not support claim | High / high | Claim schema + exact provenance + human support review; structural validation cannot certify entailment |
| Partial or scrambled extraction | High / high | Representative fixtures, page/section checks, extraction warnings; abstain/reject unsupported layouts |
| Old and new policy silently mixed | Medium / high | Immutable versions, current-only default, explicit comparison, atomic publish and lifecycle guards |
| Small local model cannot meet quality/VRAM target | Medium / high | Actual GPU/context measurements and reviewed answers; shrink model/context or request hosted choice without silent fallback |
| EN-only tuning harms French or product codes | Medium / high | Multilingual embeddings, EN/FR/simple search, tagged bilingual holdout and exact-code probes |
| Auth library maintenance/compatibility debt | Medium / high | Isolated adapter, Phase 1 spike, hashed token/CSRF/session tests; revisit choice if spike fails |
| 16 GB host overloaded by duplicate models/builds | Medium / high | One embedding worker, low batch/concurrency, pause ingestion for chat, measure WSL/host RAM; schedule image builds separately |
| Database queue evolves into bespoke scheduler | Medium / medium | Minimal leases/idempotency schema and failure tests; adopt a queue only after measured operational need |
| Prompt injection or poisoned documents | High / high | No tools/privilege changes, scoped context, output validation and adversarial quality tests; residual answer manipulation disclosed |
| Deletion leaves answers/caches/backups | Medium / high | Tombstones, derived-content cleanup, documented backup windows, restore replay tests |
| Free provider unavailable or terms change | High / medium | Dated verification, model/config pinning, mock/local path; no automatic paid fallback |
| Benchmark overfitting or judge bias | High / high | Freeze families/holdout before tuning; separate fresh/exposed results, per-category counts/uncertainty, independent later layout collection and human judgments |
| Too many features delay integrated demo | High / medium | Finish Phase 3 minimal UI early; defer dashboard, reranker/OCR and monitoring platforms |
| Protected empty Git metadata blocks Phase 1 commits | Medium / medium | Resolve initialization permissions/environment only after authorization; do not remove protected metadata |

## Remaining verification ledger

- **Verified from official public documentation:** core current release families/examples recorded in the technology table; local model tag/quantization artifact size; embedding conventions; auth maintenance notice; Gemini published pricing/terms; Render free persistence/expiry constraints.
- **Not verified:** compatible resolved package set, exact patches for unspecified tools, installed Docker/GPU capabilities, actual RAM/VRAM/latency, model answer quality, provider account/region quotas, cloud quote, domain availability and trademark conflicts.
- **Later experiments:** parser coverage on our fixtures; K/S/H baselines; multilingual and multi-turn quality; cutoff calibration; deletion/revocation races; real hosted/local comparison. No performance improvement is claimed before these experiments.

## Unresolved issues by severity (CR-07)

Severity is the consequence if an unresolved condition fails, not a claim that an unbuilt application has a demonstrated vulnerability.

| Severity | Unresolved issue | Gate / disposition |
| --- | --- | --- |
| Critical release invariant | Tenant isolation, deletion denial and citation provenance not executable/tested yet | P1.2 and each new data path require real-role tests; a failed isolation test blocks milestone approval. No customer-data/public release until relevant invariants pass |
| High | Preferred auth Strategy/CSRF and async-identity/sync-business compatibility, maintenance suitability | P1.A must pass all required cases before P1.2; failed spike triggers reviewed fallback, not custom-auth scope growth |
| High | Ollama VRAM/RAM/latency and real generation quality; final provider and regional/data-use eligibility | Measure before enabling real inference in P3.2; defaults remain mock, no automatic paid/hosted fallback |
| High before public use | Evidoc public branding conflict/clearance and commercial deployment conditions | Internal working name only; no clearance, registration, purchase or rename performed; approval required before public branding/customer data |
| Medium before deployment | Hosting quote, small-VM CPU/memory/disk feasibility, inference architecture and backup/restore journal capability | Actual itemized quote, resource test, deletion/restore rehearsal and explicit budget/deploy approval at P7; no provisioning now |
| Medium before sharing | Repository license and future commercial licensing/data obligations | Apache-2.0 remains a recommendation, not an adopted license; owner decision plus dependency/data license review before external release |
| Medium | Protected Git metadata and absent canonical master prompt | Resolve initialization permissions and separately authorize canonical prompt restoration in future scope; no Phase 0.1 metadata changes |

No material architectural disagreement with CR-01–CR-07. The limited async identity boundary and P1.A gate are the explicit compatibility correction; the modular monolith, Postgres/pgvector, private storage, worker, source provenance and complete product remain. No unresolved item grants permission to start its future check.

## Phase 0 completion report (historical snapshot)

The following records the original delivery before the user's conditional approval. Its original approval wording and validation counts are historical, not the current review state or current link count.

**PHASE REPORT — EVIDOC**

1. **Phase identifier and objective.** Phase 0: inspect workspace and prepare a reviewable technical/product design.
2. **Implemented features.** None. Produced ten Markdown specifications; application implementation remains unauthorized.
3. **Architecture decisions and justification.** Proposed modular monolith, Postgres/pgvector, durable worker, immutable source provenance, layered tenant authorization and replaceable bounded inference. See deliverables 2–7.
4. **Files created or modified.** Created only `docs/phase-0/01-prd.md` through `10-risks-and-decisions.md`. No existing project files modified; `docs/MASTER_PROMPT.md` was absent and untouched.
5. **Database/API changes.** None executed. Conceptual schema and contracts only.
6. **Tests executed, with commands and actual results.** Workspace inspection used `ls -la`, `rg --files --hidden` and ancestor `AGENTS.md` checks: no existing project files/instructions found. `rg --files` initially returned exit 1 because there were no files to list. Executed `python3 -` with an inline standard-library documentation validator: **PASS**, exit 0; exactly ten nonempty Markdown documents, balanced code fences, 18 valid relative links, no other project files created, master prompt absent and untouched. This checks document structure, not Mermaid rendering or architecture correctness. Passing application tests: none; failing application tests: none observed; skipped application tests: none scheduled; not-run: all unit, integration, E2E, security, performance and AI evaluation suites (no application exists).
7. **Performance or AI evaluation results.** None. All thresholds/resource figures are explicitly proposed targets or planning estimates.
8. **Security checks and remaining risks.** Inspected authorized workspace and public docs; did not access secrets or create external resources. Security design is unvalidated until implementation tests; key risks above.
9. **Known bugs, limitations, and technical debt.** No application exists. Dependency compatibility, hardware fit, auth integration and provider eligibility remain open. Master prompt is not yet present in the repository.
10. **Reproduction steps for user verification.** Read the ten linked deliverables, inspect the Mermaid diagrams and compare the proposed Phase 3 demo and evaluation plan with the master brief. No startup/install commands exist or were executed.
11. **Proposed next milestone.** P1.1 engineering foundation, only after review and explicit user authorization.
12. **Approval status: AWAITING REVIEW.** No ChatGPT approval or phase-transition authorization claimed.

## Phase 0.1 correction matrix

File numbers refer to the existing ten deliverables under `docs/phase-0/`.

| Finding | Updated files | Resolution |
| --- | --- | --- |
| CR-01 authentication | 02, 03, 04, 05, 07, 09, 10 | Preferred limited hashed-session Strategy, async identity/sync business boundary, explicit pre-login CSRF, fallback and bounded pre-P1.2 feasibility gate; no tested-compatibility claim |
| CR-02 isolation | 02, 04, 07, 09, 10 | Named roles/grants, safe missing-context behavior, bootstrap/membership paths, job/cleanup leases, pool resets, GUC/SQL-injection trust limits and real-role approval-blocking tests |
| CR-03 evaluation | 04, 08, 09, 10 | Family-grouped frozen holdout before tuning; fresh vs reused scores, support vs structural validity, category/sample counts, uncertainty and independent later layouts |
| CR-04 early delivery | 01, 03, 09, 10 | Small P1.1, separate P1.A, just-in-time queue/quotas/model checks, usable UI increments, early Phase 3 demo preserved |
| CR-05 Codex guidance | 01, 09, 10 | Codex sole implementer; future root AGENTS.md with required guidance, created only after authorization |
| CR-06 deletion | 02, 04, 05, 06, 07, 09, 10 | One canonical commit-time denial contract, 24-hour purge target, whole multi-source answer/dependency suppression, historical 410/foreign 404, race guards and newer deletion journal before restore |
| CR-07 unresolved decisions | 03, 09, 10 | Measured/auth/provider/hosting/naming/license/commercial gates explicitly unresolved with severity; internal name retained; no purchase/rename/provisioning |

## Phase 0.1 report

**PHASE REPORT — EVIDOC**

1. **Phase identifier and objective.** Phase 0.1: resolve seven independent-review findings in documentation only.
2. **Implemented features.** None; revised existing specifications only.
3. **Architecture decisions and justification.** Keep approved modular architecture, isolate library-required async identity persistence, limit session customization, strengthen explicit database roles and use one canonical deletion contract. No material review disagreement.
4. **Files created or modified.** Modified all ten existing Phase 0 Markdown specifications; no new project files, root guidance or master prompt created.
5. **Database/API changes.** Contracts only: roles, identity/preauth/dependency metadata, CSRF bootstrap and deleted-history behavior. No schema or API executed.
6. **Tests executed, with commands and actual results.** Read-only inspection and official authentication/Postgres documentation review; Python standard-library documentation checks run via `python3 -` for ten-file scope, baseline hashes, relative links/anchors, fences and correction coverage. Exact output is recorded with the final validation below. No packages installed. Application/auth/Postgres/E2E/security/performance/model tests: NOT RUN; no application exists. No skipped or failed application results are invented.
7. **Performance or AI evaluation results.** None; memory/latency/quality/hosting feasibility remain unmeasured.
8. **Security checks and remaining risks.** Roles, pool contamination, SQL injection trust limits, preauth/session lifecycle and deletion/restore tests specified; not certified by documentation inspection.
9. **Known bugs, limitations, and technical debt.** Compatibility and operational risks in the severity table remain future executable gates; no source-code implementation to test.
10. **Reproduction steps for user verification.** Review correction matrix, authentication section, role table, canonical deletion contract, evaluation freeze protocol and P1.1 acceptance in the linked specifications. Compare current file hashes/scope and documentation validator output.
11. **Proposed next milestone.** Independent acceptance of Phase 0.1, then explicit authorization for P1.1 only. P1.A is a later separately approved gate before P1.2.
12. **Approval status: AWAITING REVIEW.** User communicated conditional Phase 0 approval; no correction acceptance or implementation authorization claimed.

### Documentation validation output

Executed `python3 -` with an inline standard-library validator and compared the resulting SHA-256 file map against the pre-edit baseline captured in this session. Output (exit 0):

```text
PASS: 10 nonempty Markdown documents; balanced fences; 27 valid relative links (12 anchors).
PASS: 7/7 correction coverage checks.
PASS: baseline comparison: 10 existing specifications modified; 0 files added; 0 files removed.
PASS: no legacy guidance references; no root AGENTS.md or docs/MASTER_PROMPT.md created.
```

Coverage checks confirm the presence of each correction's required contract sections; they do not execute auth/RLS/deletion behavior or establish semantic correctness. Manual cross-document review checked persistence boundaries, roles, milestones, evaluation counts/splits, deletion state/HTTP behavior, retention and approval status. Mermaid rendering, package compatibility and all application tests remain NOT RUN. No installation, Git initialization, infrastructure creation or paid-service invocation occurred.

## Pasteable independent-review summary

Codex revised only Evidoc's ten existing Phase 0 specifications for CR-01–CR-07. Preferred authentication is FastAPI Users credential handling plus a limited hashed opaque-session Strategy and explicit pre-login/session CSRF; async identity persistence is isolated from sync business transactions. A one-day P1.A feasibility gate precedes P1.2; Authlib OIDC with an approved IdP is the reviewed fallback if needed. Database roles/grants, context failure behavior, membership/bootstrap access, worker leases, pool reset and SQL-injection trust limits now have real-role blocking tests. Evaluation preserves 30/80 questions, freezes grouped holdouts before tuning, separates fresh/exposed results and citation validity/support, reports counts/uncertainty, and plans a later distinct-layout collection. One deletion contract enforces immediate source/history denial, full affected multi-source-answer suppression, 24-hour cleanup target and newer deletion-journal replay before restored traffic. P1.1 remains minimal; future root guidance is AGENTS.md. Local inference/provider eligibility, auth compatibility, hosting, public branding and licensing remain unresolved until measured/authorized. No application code, installation, Git initialization or infrastructure work occurred. Requested outcome: independently accept corrections or request amendments; P1.1 has not started.

**PHASE 0.1 COMPLETE — AWAITING INDEPENDENT REVIEW. NO APPLICATION CODE WRITTEN.**
