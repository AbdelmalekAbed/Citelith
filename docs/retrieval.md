# Workspace passage retrieval

Lexical is the default. It uses the existing English text search profile and remains available with the worker stopped. Semantic and Hybrid are explicit choices. The same session, origin and CSRF checks apply to all three modes.

## Evidence discovery

1. Select a workspace. An Owner or Admin uploads a supported fictional document, chooses **Inspect text**, then **Extract text**, **Index document** and **Generate embeddings**. Wait for completion with the [local worker](embedding-worker.md) running. Members can search without write access.
2. Below Documents, choose **Evidence discovery**. Enter a question or keywords and select **Find evidence**. This sends a Semantic search for up to five passages. The coverage count includes indexed documents only. An unindexed upload is outside that count. When coverage is partial, finish embedding the remaining documents before relying on the search.
3. Expand a filename to read the exact canonical excerpt. The range starts at zero and excludes the end. TXT and Markdown show lines, PDF uses physical pages and DOCX uses structural positions. Expand **All source locations** for intermediate locations on longer cards. A card shows a passage of up to 600 characters in full. For a longer one it shows the part that contains the most query words, with **Show more** for the rest. **Open source** shows a bar beside the lines of the retrieved passage, marks the query words inside it and scrolls to the first one. **Back to search** returns focus to the card when it is still present. The preview may include more context or require **Continue text**. When the browser window regains focus, the page checks access and the document list again. The question and results stay if nothing changed, and are removed if a listed document changed or access can no longer be confirmed.
4. Check **Compare** on two or more cards, then **Compare selected**. The selected passages stay in rank order and stack on narrow screens. **All passages** returns to the results. Editing the question, submitting a new search or leaving discovery clears the comparison. Selections are held in memory only.
5. Check the documents yourself. A related date, price or policy can describe a different event. Rankings do not indicate truth or completeness. The interface makes no conflict or answerability judgment. No matches only describes this search. If the model is unavailable, check the worker or explicitly switch to **Search workspace** for Lexical.

### Highlighting

Highlighting explains a result. It never changes which passages are returned or their order. The browser finds the words, with the same rules for cards, comparison and the source preview:

- Case, accents and the kind of dash are ignored, so `CNN-LSTM` marks `CNN–LSTM` and `modele` marks `modèle`.
- English word endings follow the PostgreSQL stemmer, so `payments` marks `payment`. French endings have no rules of their own yet.
- Common French and English filler words are skipped. If a keyword result contains only such words, they are marked and the card says so.
- A term such as `CNN-LSTM` is marked whole. Its parts are marked separately only in a passage without the whole term.
- When no query word is marked, the result says **No matching keywords were highlighted. Check the passage for relevance.** The passage can still share filler words with the query, and retrieval alone does not establish that it is relevant.

Marked words are bold and underlined as well as coloured, and the preview lists them in text. Marks appear only after the displayed text has been checked against the cited passage. **Find in passage** looks for the typed text with the same case, accent and dash rules. If that text is absent, it looks for its words.

If the keyword search configuration changes, update `frontend/src/search/stem.ts` and the stop words in `matching.ts` with it.

### Citation contract

For all modes, delivery re-reads each published chunk with its exact span in the restricted transaction. It checks the UTF-8 SHA-256 and the canonical Unicode slice. A reconstruction mismatch fails closed with HTTP 503 `source_unavailable`. Discovery uses the existing version-scoped GET extraction preview with the `X-Evidoc-Chunk` UUID header and the exact chunk start as `offset`. This optional header binds the first navigation to a still-visible published chunk. An unknown or mismatched reference is denied. Ordinary source browsing and subsequent preview pages use the original authorization checks. Identifiers grant no access. Only the initial preview starts at the cited range. Questions, excerpts and comparison state never enter the address bar.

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
