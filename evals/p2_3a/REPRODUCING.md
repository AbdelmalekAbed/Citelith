# Reproducing the frozen lexical study

Read the original frozen [methodology](README.md) and [manifest](corpus.json). Do not modify those inputs or the [freeze](freeze.json) after results are known. Their SHA256 values are embedded in [selected profile](selected.json) and [first selected evaluation](results/selected-evaluation.json). `queries.json` contains independent canonical ranges and supporting quotes; chunk UUIDs are not ground truth.16 original fictional documents,8 unrelated families split4+4,20 queries per split,16 answerable/4 no-answer per split. Each query has exactly one evidence group. English and French strata each contain8 answerable questions per split. All four supported formats appear on each side. This is an engineering fixture, not independently human-reviewed production relevance data.

From repository root, with existing PostgreSQL and locked dependencies:

```bash
# Only if there is no recorded disposable fixture already:
.venv/bin/python scripts/auth_test_database.py create
# Development reproduction only; original outputs are protected against overwrite:
.venv/bin/python scripts/compare_lexical_profiles.py --output-directory .cache/p2.3a/dev-reproduction
# This is now an EXPOSED held-out regression rerun, not an unseen test:
.venv/bin/python scripts/evaluate_lexical.py --output .cache/p2.3a/evaluation-rerun.json
.venv/bin/python scripts/measure_index_resources.py
# Finish all regression/browser uses before guarded cleanup:
.venv/bin/python scripts/cleanup_document_browser.py
.venv/bin/python scripts/auth_test_database.py drop
```

Both evaluation scripts refuse to overwrite existing results. New paths must be explicitly chosen. Do not rerun fixtures concurrently with pytest or browser identities: evaluation creates/removes only fixture rows but uses the shared test lifecycle. Development comparison uses PostgreSQL temporary tables and fictional originals; selected evaluation uses actual restricted-role upload → extract → index → SQL search, checks canonical expectations, and tears down its fixture. Main rows are never seeded/reset. Resource measurements use three additional fictional text inputs, not held-out questions. PostgreSQL localhost access can require sanctioned execution outside the Codex network sandbox.

The development grid has32 configurations:2 chunk strategies ×4 configurations (`simple`, English, French, max-three) ×2 query grammars ×2 rankers, normalization32, top-k10. Selection key is Recall@5, then MRR@10, then nDCG@10, then no-answer empties; stable experiment order resolves ties toward fixed/English/plain/rank_cd. Fixed and source strategies tie on this dataset. Frozen production size1000/overlap150 is in code points. Production stores one English vector; max-three remains experiment-only. Chosen profile was frozen before the first selected held-out execution; later implementation security/resource fixes did not retune retrieval.

Binary relevance requires matching original document and **full containment** of the authored supporting quote. Recall counts distinct covered groups at k1/3/5/10. MRR is reciprocal first relevant rank≤10. nDCG uses gain1 for a rank covering any previously unseen group,0 for overlapping duplicates, discount1/log2(rank+1), ideal one distinct group per rank up to10. Each current query has one group; metric unit cases also exercise duplicate and multiple groups. Means exclude the4 no-answer queries per split. No-answer empty fraction is separate and is not an answerability classifier. Latency p50 is median of20 samples; p95 is nearest-rank position19/20. Actual selected latencies include restricted SQL/RLS/driver/final checks, exclude upload/extraction/indexing and HTTP/browser transport.

[First development results](results/development.json) preserve every configuration/case; [first selected results](results/selected-evaluation.json) preserve per-query ranking/coverage/latency, source counts, sizes and actual plans. Both splits score0.75 across the six answerable metrics. Each no-answer split returns empty4/4. Paraphrases without shared vocabulary fail; English applied to French has morphology/stop-word limits. Unanswerable fixtures are relatively easy and not calibrated adversarial negatives.8 families/40 questions do not establish generalization; after exposure these families are regression data. Independent human annotation review, harder negatives and a fresh external held-out set remain future evaluation work. No arbitrary quality threshold or production claim is made.
