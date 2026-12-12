# P2.3b.2 lexical performance gate

These PostgreSQL 18.7 JSON plans come from the guarded fictional fixture. Both use the restricted `evidoc_runtime` login, tenant context, actual session and `row_security=on`. They contain fictional parameters and generated fixture IDs. The legacy SQL is copied from `39827bee12c37eca4b1380c01dcb91988071d646`.

The final input was appended after the original five workloads. It brings the workspace to six indexed documents and 2,524 chunks. The plans use the exact broad `record` query at limit 1. The separate longer timeout applies only to isolated diagnosis. The API runs with the normal one-second ranking statement deadline.

To reproduce the API and plan evidence, first provision the guarded test database and pinned offline model through the setup guide. Use the same six-workload script at the matching schema and backend revision:

```bash
.venv/bin/python scripts/measure_lexical_recovery.py --output .cache/lexical-after --equivalence
.venv/bin/python scripts/evaluate_lexical.py --compare-baseline --output .cache/lexical-frozen.json
.venv/bin/python scripts/check_index_integration.py
```

For a baseline rerun, use the starting backend and schema revision in an isolated checkout. Copy `scripts/measure_lexical_recovery.py` and `evals/p2_3b_2/lexical/baseline.sql` into the same relative paths in that checkout. Omit `--equivalence`. Run against the recorded fixture only, one invocation at a time, and use a fresh output directory. The candidate's equivalence switch downgrades and restores the **disposable** schema around the baseline exact-row comparison. The frozen corpus command treats the former held-out families as exposed regression data.
