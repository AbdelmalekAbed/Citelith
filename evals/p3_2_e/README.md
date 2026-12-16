# Evidoc P3.2-E · Development benchmark v1

[Self-contained annotation review](annotation-review.md) · [Protocol and formulas](methodology.md) · [Freeze manifest](freeze.json) · [Development strata](development/strata.md) · [Engineering report](../../docs/reports/P3.2-E-retrieval-evaluation-report.md)

**Held-out Q41–80 were evaluated once on CR-01 v2 (2026-12-16); see [held-out-v2](held-out-v2/) and the [held-out report](../../docs/reports/P3.2-E-held-out-report.md). Do not rerun `heldout.py`: those questions are exposed.** Development retrieval results remain below. To review, upload annotation-review.md alone. It contains every question, rationale, gold alternative, named distractor, locator and complete extracted source text. Use freeze.json for its digest. For exact offsets use the fenced text without the Markdown separator newline. The four JSON files questions, annotations, partitions and canonical provide the same material for programmatic inspection. The source originals are under sources. The approved checkpoint and all older exposed data are separate.

## Offline verification

Run from the repository root using the project's Python 3.13 environment. Use the pinned local dependencies. The scripts require normal Python assertions. No additional package is needed.

```bash
.venv/bin/python evals/p3_2_e/freeze.py
.venv/bin/python evals/p3_2_e/check_results.py
.venv/bin/python -m pytest -q evals/p3_2_e/test_metrics.py
MYPYPATH=backend/src:backend/tests:scripts .venv/bin/mypy evals/p3_2_e/*.py
```

The one-time authoring command was `.venv/bin/python evals/p3_2_e/freeze.py seal`. It refuses an existing manifest. Do not reseal or overwrite the evaluated collection. Use a new version for independently approved corrections.

To recompute the development summaries and SVGs without any database or inference, choose a fresh ignored output directory and copy the two recorded request journals. The script rejects missing, duplicate and foreign query/method pairs.

```bash
mkdir -p .cache
out=$(mktemp -d .cache/p32-replay.XXXXXXXX)
cp evals/p3_2_e/development/{quality,timing}.jsonl "$out/"
.venv/bin/python evals/p3_2_e/report.py "$out"
cmp "$out/summary.json" evals/p3_2_e/development/summary.json
diff -r "$out/charts" evals/p3_2_e/development/charts
```

## Fresh development replication

Require the existing local PostgreSQL roles and [pinned worker setup](../../docs/embedding-worker.md). Use no model or database overrides. Do not share this fixture with any other task. Check that no test fixture is pending first. The guarded helpers use only the recorded disposable database. The first command creates one and must succeed. Stop on any failed prerequisite. The test harness clears fixture rows during setup and teardown.

```bash
.venv/bin/python scripts/auth_test_database.py create
out=$(mktemp -d .cache/p32-repeat.XXXXXXXX)
.venv/bin/python evals/p3_2_e/bench.py catalog "$out/catalog.json"
cmp "$out/catalog.json" evals/p3_2_e/canonical.json
.venv/bin/python evals/p3_2_e/bench.py development "$out/development"
.venv/bin/python evals/p3_2_e/report.py "$out/development"
.venv/bin/python scripts/auth_test_database.py drop
```

Always clean up the fixture created by this run, including on error. The catalog verifies all sources without search. The development runner uses a fresh output path and journals attempts before continuing. A replication after exposure does not replace the first recorded quality pass. Timings, UUID ties and local resource measurements can vary.

## Reading the results

- preparation.json contains runtime identity, schema, coverage and per-document elapsed seconds. memory.json samples the supervisor and its direct child. cold.json isolates a fresh-worker observation.
- quality.jsonl is the raw top-five log. Join document and [start,end) to canonical.json for exact text. Match details may include a smaller dense interval. timing.jsonl contains repeated requests only.
- scored.json preserves each rank's matched and novel groups (zero-based), overlap and distractor flags. summary.json includes the raw sums, means, paired differences and family bootstrap intervals. A single method's delta is its mean against zero. All percentages in the report use unrounded scores.
- navigation.json and denials.json record actual preview and invalidation checks. No application secrets or private account IDs are needed for review.
