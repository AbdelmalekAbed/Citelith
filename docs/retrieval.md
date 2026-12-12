# Workspace passage retrieval

Lexical is the default. It uses the existing English text search profile and remains available with the worker stopped. Semantic and Hybrid are explicit choices. The same session, origin and CSRF checks apply to all three modes.

## API

Send a JSON POST to `/api/v1/workspaces/{workspace}/search` with `query`, optional `limit` 1–10 and optional `mode` (`lexical`, `semantic` or `hybrid`). The engine binds the query as a SQL parameter or passes it over private local IPC. The query belongs in the request body. Results are actual bounded canonical chunk passages with exact interval and location metadata. A dense hit also includes its best matching representation's source interval, ordinal, cosine distance and locations. Inspect source opens the existing authorized preview at the match offset when present.

`requested_mode`, `executed_mode`, `state` and `coverage` describe what happened. Coverage counts currently eligible published lexical and semantic documents and chunks plus published dense representations for the pinned profile. A partially embedded workspace searches available dense sources. Hybrid does the same and also ranks all eligible lexical sources. The UI reports the actual document counts.

| Condition | Result |
| --- | --- |
| No matching lexical passages | HTTP 200, `state=searched`, empty items for lexical |
| No completed semantic index | HTTP 200, `state=no_semantic_index`, empty items and null executed mode for Semantic or Hybrid |
| No lexical matches in Hybrid | The dense candidates retain their reciprocal ranks |
| Local worker unavailable | HTTP 503 `model_unavailable` for a request that needs inference |
| Query inference deadline | HTTP 503 `query_inference_deadline` |
| Ranking statement or overall deadline | HTTP 503 `query_deadline`; a failed channel fails Hybrid |
| Chunk appears in both rankings | One chunk with both rank contributions and the matching dense interval |
| Authenticated Member loses source access | Fresh source checks exclude the changed source; session or membership failure denies the request |

Passwords, query text, vectors and source payloads stay out of application logs and telemetry. The application stores no queries, query embeddings, search results or histories. Browser state is in memory. The UI clears access-dependent data and abandons late results during known session, workspace or source changes. A source deletion after the final authorized transaction may occur during response delivery, and committed source-health state updates once an existing integrity check records the fault.

## Exact ranking

Both queries constrain workspace, profile and exact source eligibility before ranking. Migration 0009 uses the verified chunk-to-index parent and applies source guards as the actual runtime login. Migration 0010 applies the same pattern to completed exact-parent dense jobs and vectors. FORCE RLS, privileges, immutable parent tuples, publication and cleanup remain database enforced. Final document locks, current source and job checks and session/membership revalidation cover the delivered result set.

Semantic ranks the minimum exact cosine distance among a chunk's valid representations. Within a chunk, tied distances choose the smaller representation ordinal. Across chunks, ties use document UUID, chunk ordinal and chunk UUID. Multiple subwindows increase the opportunities for a near match, so this rule can favor chunks that required more representations. Report this as a quality limitation. Cosine scores describe vector proximity. Lexical scores describe text ranking. Neither measures whether a question can be answered.

Hybrid uses reciprocal rank fusion over deduplicated lexical and dense rankings. Each entry contributes `1 / (60 + rank)` independently in each channel, with 10 candidates per channel. Larger is ranked first, with the same deterministic chunk tie-breaker. The selected depth won on bounded work after quality tied across the development grid. The operator records no similarity rejection threshold. [Frozen profile](../evals/p2_3b_2/comparative/selected.json)

## Review and limits

The service uses a single isolated local CPU child. Search authentication precedes forwarding, and late delivery is checked after inference and ranking. Each client request retains the existing eight-second timeout. The API budgets 7.5 seconds and keeps the one-second ceiling on ranking statements. The worker supports bounded query dispatch at document-batch boundaries. [Worker IPC contract](embedding-worker.md) · [Lexical benchmark](reports/P2.3b.2-lexical-recovery.md)

These limits and benchmarks apply to the measured local fixture. Role GUCs are trusted application context. The operator must keep host credentials, logs, runtime and database access private. Database logs configured externally must avoid statement parameters and any copied query content. Python/Expat patch review, backup-deletion replay, and production operational security remain deployment blockers. The comparative evaluation uses fictional data. Fresh held-out evaluation requires independent approval of [the frozen annotations](../evals/p2_3b_2/comparative/annotation-review.md).
