# Evidoc — Evaluation plan

## P2.3a implementation note (2026-12-11)

The user approved P2.2b locally and authorized only deterministic chunks and PostgreSQL native lexical retrieval/evaluation next. The [current indexing contract](../indexing.md) and [source review plan](../decisions/P2.3a-indexing-plan.md) resolve historical requirements for this slice. Exact fixed1000-code-point windows/150 overlap, immutable composite source parents, FORCE RLS, authorized SQL before rank/limit, source health/deletion propagation and numeric-only cleanup are implemented. Native English/plain/ts_rank_cd32 is a lexical baseline, not BM25, token-based model chunking, semantic/vector/hybrid retrieval or RAG. The [fictional evaluation](../../evals/p2_3a/README.md) freezes family-separated labels before retrieval and reports imperfect quality without a production claim. Embeddings, future model representations and backup-deletion journal remain unimplemented and require separate authorization. Public deployment is blocked on Python/Expat patch review. Older proposals below are historical and do not expand current authorization.


Status: experimental protocol and provisional decision rules. No corpus, baseline, scores, latency measurements or tests have been produced in Phase 0. Final numeric quality gates will be proposed after inspecting reviewed examples and baseline results, then frozen before evaluating a held-out set.

## Dataset and one-person review workflow

Create original fictional source documents with stable hashes, physical pages/sections and effective/superseded version metadata. The user reviews factual consistency before question labels. Drafting questions with a model is allowed, but model labels are not gold. Separate answerable, unsupported, contradictory and unauthorized cases; an unauthorized fact present in another workspace is still unanswerable to the given actor.

| Primary category | Phase 3 minimum | Phase 5 minimum |
| --- | --- | --- |
| Direct factual | 7 | 18 |
| Paraphrased | 5 | 14 |
| Multiple passages/documents | 5 | 14 |
| No supported answer | 5 | 12 |
| Conflicting versions/policies | 4 | 10 |
| Unauthorized workspace content | 4 | 12 |
| Total unique reviewed questions | 30 | 80 |

Within those totals, include at least six French/mixed/cross-language questions in Phase 3 and twenty in Phase 5, balanced across categories; English remains the main demo corpus. Include product-code exact matches, outdated-vs-current questions, ambiguous follow-ups and source deletion/update scenarios. Additional deterministic security tests are not counted as reviewed QA questions.

Each case stores: stable ID, family_id, corpus collection ID, dataset version, actor and allowed workspace, question and language, primary category/tags, selected document versions/query mode, expected answerable/abstain/conflict/denied behavior, required atomic facts, gold evidence sets anchored to source hash + span offsets, forbidden claims, reviewer/date/status, development/holdout split and freeze manifest hash. Multiple acceptable evidence sets must be represented as alternatives rather than penalizing equivalent references.

Practical workflow: review batches of five in Markdown/CSV with direct source locations; accept/edit/reject the proposed facts and evidence, then mark reviewed. Budget roughly 15–25 minutes per batch as a planning estimate; actual review time depends on document complexity. Re-review changed cases and a sample of prior labels. At 30 cases aim for 20 development / 10 held-out cases, with actual counts determined by intact families. Human review of gold labels is allowed before freeze; model outputs/holdout aggregate results must not guide configuration selection.

## Independence, freeze and later collection (CR-03)

Assign family_id before splitting: related paraphrases, EN/FR translations of the same question, shared underlying fact/evidence combinations, and closely related version-comparison questions stay together. Multi-hop cases connecting families place those related cases into one split group. Run a duplicate/family-overlap check; no family may occur in both development and holdout. Similar word choice alone is not a substitute for manually reviewing shared evidence/intent. Document any category imbalance caused by grouping rather than breaking groups to make attractive counts.

**Freeze holdout cases, labels, family assignments, corpus hashes and split manifest before running retrieval comparisons or selecting chunking, embedding, thresholds, fusion weights or prompts.** Use only development cases for baseline analysis and configuration choice. Calibrate provisional numeric gates on development evidence, record them and lock the selected configuration before a single held-out scoring pass. Record the run/config hash and every exclusion/failure. Gold annotation corrections require a versioned erratum; do not rewrite difficult test cases into easy ones. If held-out failures are used for tuning, label that set exposed regression data and collect a fresh holdout before claiming new independent improvement.

At 80 reviewed questions, retain the 30 original cases and their immutable family/split history. Aim for roughly 50 development, 10 previously exposed Phase 3 holdout/regression cases and 20 fresh held-out cases, subject to intact families. Keep original holdout scores as historical results; do not pool reused and fresh cases and call all 30 unseen. Fresh test families must have no development/exposed paraphrases, including across dataset versions. Report separate fresh/legacy/development results and counts. This does not change the minimum 30/80 reviewed totals.

Later, plan a **separate generalization collection** (P6, or before any broad customer-quality claim): at least 20 newly reviewed questions on independently authored documents with different styles/layouts, not simple reformats/paraphrases of the distributor fixtures. Include long multi-section manuals, dense or merged tables, repetitive headers, two-column PDFs and French mixed-language policies. Record extraction failures and clearly identify unsupported scanned pages (OCR remains separately approved scope). Freeze this collection before running the selected pipeline; do not tune on its results and still describe them as independent. Use it to test corpus/layout transfer separately from the core 80-question regression study. It must not delay the early Phase 3 demo.

## Baselines and controlled runs

Run K keyword, S semantic and H hybrid defined in [RAG design](06-rag-design.md), with identical corpus snapshots, ACL actor, query scope, chunks, top-k and version policy. Record exact model/config/code/corpus hashes and environment. Keyword is PostgreSQL full-text ranking, not an unimplemented BM25 claim.

First evaluate retrieval alone using real pinned embeddings for S/H; deterministic embedding mocks cannot establish semantic retrieval quality. Then evaluate answer generation with a fixed approved provider/model, prompt and bounded context. Run all cases once for the initial report, repeat real generations three times on a representative subset to estimate variability; temperature zero is not a determinism guarantee. Report warm/cold timing separately. Compare reranking/chunking/query changes one variable at a time with the same frozen corpus and a separate run ID.

No LLM needed for security or provenance invariant tests. Routine CI uses mocked providers/embeddings and recorded deterministic fixtures. Real embedding integration is a separate reproducible check; real LLM evaluations run explicitly within approved quotas, never silently in CI. A real-generation evaluation may span several days under the initial daily limits; never raise limits merely to complete a benchmark without the owner's decision.

## Metrics and interpretation

| Metric | Operational definition |
| --- | --- |
| Evidence Recall@5/@10 | Fraction of required gold evidence groups covered by retrieved chunks; a group counts when a chunk overlaps its labeled supporting span. For multi-passage cases also report complete-evidence-set success |
| MRR@10 | Reciprocal rank of first relevant chunk, averaged over answerable cases; does not measure all multi-hop evidence |
| Citation validity | Fraction of references whose authorized immutable source, location and exact excerpt resolve; structural automated check |
| Citation support precision | Human judgment: cited evidence supports the associated atomic claim / cited claims reviewed |
| Citation coverage | Material factual claims with supporting citations / all material factual claims; include uncited factual prose |
| Groundedness | Human-supported atomic claims / all material claims; separately record correctness against gold and unsupported statements |
| Answer utility | Reviewer rubric 0 incorrect/unusable, 1 partial, 2 complete/useful; do not equate citation presence with correctness |
| Abstention | Correct abstention on unsupported/unauthorized cases and false-abstention rate on answerable cases; report both |
| Conflict handling | Both conflicting positions cited, ambiguity explained, no unsupported precedence; case-level pass/fail |
| Isolation | Zero foreign content/metadata in candidates, provider input, answer/citations and direct reads, plus zero unauthorized writes |
| Latency | p50/p95 extraction, embedding, retrieval, generation and end-to-end; corpus size, hardware, concurrency and warm state recorded |
| Usage/cost | Actual known input/output/reasoning tokens; estimated cost with dated rate snapshot; unknown usage flagged, never replaced with zero |

No-answer cases have no recall denominator; exclude them from retrieval recall and report their evidence-gate behavior separately. Unauthorized cases test both authenticated denials and absence of foreign content. Compare-mode cases may include historical versions; current-mode gold may not require superseded evidence. Unit tests confirm metric calculations on hand-worked ranked lists.

Structural citation validity is a hard integrity check, **not** evidence entailment: a real page and exact quote can still be irrelevant to a claim. Human citation-support precision, claim coverage, groundedness and utility must be reported separately; no aggregate named citation accuracy may silently combine them. Mark unreviewed semantic judgments not-run, rather than infer support from valid IDs or model confidence.

Every report includes per-primary-category and per-language results, numerator/denominator, number of question families, abstentions, failed requests, exclusions and split. Report macro averages alongside pooled metrics when meaningful; zero-case strata are N/A. Show uncertainty: use binomial intervals for case-level pass proportions and family-grouped resampling intervals for retrieval averages only when sample size supports interpretation. State interval method and dependencies; otherwise report full per-case outcomes and label the interval unstable/unavailable. Four questions imply 25 percentage-point jumps per outcome; 100% on a tiny sample does not prove general reliability. Never interpret a +0.05 retrieval change as robust evidence without counts, paired failures and uncertainty. No achieved values are asserted here.

## Proposed acceptance process

**Hard invariants from the outset:** 100% of deterministic authorization/provenance/limit tests pass; zero foreign evidence delivered; every displayed citation structurally valid; no network model calls in mocked CI; no partial index publication or deleted-document resurrection. A single failure blocks milestone acceptance regardless of average QA score.

**Provisional quality targets to discuss after baselines:** Recall@5 at least 0.80 overall and complete-evidence-set success at least 0.70 on multi-passage questions; supported-claim precision/groundedness at least 0.90; unsupported-answer abstention at least 0.90; false abstention at most 0.20. At Phase 3 also require all six curated demo scenarios to pass human review. These are proposed future gates, not achieved values and not substitutes for reviewing category-level failures. Convert targets to attainable integer counts for the frozen dataset before acceptance.

**Provisional performance targets:** on the declared local envelope, warm scoped retrieval p95 under one second excluding provider generation (report query embedding separately), warm first answer under 30 seconds p95 with the approved generator, text-document processing under two minutes for the representative short demo files. The API's 60-second deadline is a safety bound, not a speed goal. Measure memory against the [technology budget](03-technology-decisions.md). Revise targets openly if baselines demonstrate hardware constraints.

Choose H over the simpler baseline only when paired development results show a useful gain (proposed at least +0.05 Recall@5), without material regression on any safety category and with acceptable latency; otherwise ship the simpler configuration. If targets fail, record failure and recommend a bounded correction for review rather than manufacturing a passing score or silently weakening gates. Held-out reporting must include all failures and exclusions.

## Reproducibility and bias controls

Future versioned artifacts: `evals/corpus/manifest`, `evals/datasets/<version>/questions.jsonl`, retrieval configs, human labels and `evals/results/<run_id>/` containing metadata, per-case results, aggregate metrics and an error analysis. These are planned paths, not files created in this phase. Synthetic public-safe corpus fixtures may be checked in; private data/results may not.

Capture Git revision, model/tokenizer revisions, dependency lock hashes, corpus hashes, random seed, timestamp, provider generation parameters, quotas, retries, hardware and failures. Model aliases can drift; record returned model version where available and disclose unresolved drift. Unit tests verify artifact schemas and metric computations; integration runs restore the exact corpus before comparisons. Human review is the primary answer judgment initially. A later model judge is a secondary signal with disclosed model, prompt, disagreements and same-model bias; never use an LLM to certify tenant security.
