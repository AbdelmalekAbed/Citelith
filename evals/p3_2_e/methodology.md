# Retrieval benchmark v1 · protocol fixed before search

## Population and isolation

The target is evidence discovery in a small workspace with mixed prose, registers and notices. The 30 original fictional files contain no user data. Their source bytes are authoritative. They cover a bindery, stage rental, tasting stall, alterations cooperative, concert service, nature reserve, exchange desk, signage study, delivery route and ice club. Registers deliberately contain routine operational numbers. Several documents share a ledger or amended notice genre. The ten families use different entities, exercises, units, layouts and decisions. This tests passage selection among many routine rows. It is not representative sampling of all business language or truly book-length prose.

Each family contributes three sources and eight questions. Development comprises Vellum, Jonc, Brine, Tissel and Orbit (Q01–40). Dune, Sedge, Luciole, Spool and Givre (Q41–80) are held out for independent review. Each half has 20 English and 20 French queries, including 20 cross-language cases. Source language is fixed within each family. Direction is query → source. Each half has eight direct, six paraphrase, five identifier, five numeric or date, five multi-passage, three conflict and eight unsupported cases. Secondary tags may overlap. The groups of related questions, all alternative versions and all three files for each entity stay together. No previous retrieval result is pooled with this run.

The inventory action uploads each file and runs the production extraction and index endpoints, without embeddings or searches. The development action separately ingests only development documents, checks canonical identity and coverage and submits only Q01–40. No held-out action is implemented. Leakage checks include exact IDs, family and source references, entity tokens, repeated seven-word source sequences ignoring digits and punctuation, normalized duplicate queries and high character similarity across halves (SequenceMatcher ratio ≥ 0.83). These mechanical checks cannot prove semantic independence. Read all annotations in context. No LLM judges or generated answers.

## Gold and relevance

Unicode intervals [a,b) refer to the exact canonical text. A hit matches an interval only for the same logical document and full containment. A good fragment split across two hits without full containment earns no credit. Source references are independently bound to the current upload and immutable version at runtime. Grade 3 is sufficient evidence for a single-group question. Grade 2 is a necessary component of a multi-group or conflict question, partial in isolation. Grade 1 identifies a specific related but insufficient distractor for an unsupported question. All other passages receive operational grade 0 (unlabelled, scored as irrelevant). This is a finite set of labels. A reviewer may discover additional alternatives or plausible distractors. A conflict requires both versions and carries no automatic resolution. A source, including an old edition, is never marked relevant in its entirety by association.

All groups are required. Any alternative in a group suffices. The validator requires every interval to fit a real chunk and no real chunk to satisfy two distinct groups for a question. The first occurrence of each group receives credit. Further copies, including valid alternatives from other documents, contribute nothing to ranking credit. The API's returned order breaks ties. Runtime UUID tie breaks may vary between new fixture loads. The immutable journal preserves the actual ordering and scores.

## Estimands

Use the first five returned passages, including duplicates in rank positions. Let G be the number of required groups and C(k) the number first seen through rank k. Failure and empty requests get zero retrieval utility. Missing ranks up to five are empty. Macro means weight each question equally. Every stratum in summary.json includes n and the sums before division. Quality scores are restricted to G > 0, including conflicts.

| Metric | Per-question definition |
| --- | --- |
| Recall@1, @3, @5 | C(k)/G. Mean evidence-group coverage@5 equals macro Recall@5. Micro coverage uses sum C(5) / sum G. |
| Precision@5 | Number of ranks contributing any new group divided by five. A unique single fact can reach 0.2. |
| MRR@5 | Inverse first rank contributing a group, zero on a miss. |
| nDCG@5 | Sum over newly recovered groups at rank r of (2^grade − 1)/log2(r+1), divided by the same sum for all distinct groups sorted by decreasing grade at ranks 1…min(5,G). Grades 0 and 1 have zero gain. Grades are constant within the current query so the normalization cancels the grade factor. |
| Hit rate and complete coverage@5 | Indicators C(5)>0 and C(5)=G. The latter is primary on multi-source cases. |
| Diversity@5 | Distinct document count divided by returned count, zero if none. |
| Redundancy | Count of hits containing gold but adding no unseen group divided by total hits. Report physical overlap separately as hits intersecting any earlier interval in the same document divided by hits. Undefined with no hits. |
| Zero and nonempty | Successful empty and successful nonempty counts divided by all attempts, separately. |
| Failure and timeout | Failed requests including timeouts divided by all attempts, plus timeout subset divided by all attempts. |
| Unsupported | No conventional relevance metrics. Count hits, queries with a labelled near match, near-match passages and nonempty requests. Describe returned scores within each method only. Semantic scores are cosine similarities, never confidence. Nonempty retrieval neither generates a hallucination nor measures an abstention mechanism. |

Language, category, direction, single versus multiple groups, source format and location slices use query-level scores. A case contributes once to each format and document third containing the midpoint of any acceptable span, or named distractor for unsupported queries. These slices overlap. They are not individual component success rates. Sparse strata remain descriptive.

Use a family-cluster percentile bootstrap with replacement (4,000 draws, Python Random seed 320016). In a stratum with F observed families, each draw selects F whole families, retaining all eligible queries and their weights, including repeated clusters. Compute the query-weighted mean or mean of within-query method differences on exactly those draws. Report the 2.5 and 97.5 percentiles by linear interpolation at (n−1)p. No interval for one family. With only five clusters, uneven supported counts and synthetic examples, intervals can collapse or miss real variation. No significance claim or minimum score is defined.

## Execution and integrity

Authenticated in-process HTTP through the normal ASGI app and restricted runtime. PostgreSQL English plain FTS, pinned multilingual E5 Small QInt8 on CPU, exact cosine and Hybrid RRF 60 with ten candidates per channel. No cutoff or change to scoring. Configuration and artifact hashes are in configuration.json and freeze.json. No network or browser rendering time is measured.

Run serially, one worker with eight threads. Record upload, extraction, lexical indexing and embedding completion wall seconds, including 100 ms status polling. Worker launch precedes ingestion. Quality uses one pass in ascending query order, rotating the first mode between Lexical, Semantic and Hybrid for successive questions. Then time two separate warm rounds in reverse and forward query order, rotating the starting mode by round. No selective retries. Time from HTTP client invocation through complete response delivery. Include failures in latency, report p50, p95 and maximum. Restart only the evaluator's worker after warm tests. Send Q01 Semantic at socket availability and record both request time and process launch to response. This is one process-cold observation with warm operating-system caches. Linux VmHWM at observation points is a per-process high-water mark, not simultaneous combined usage.

On each request compare scope, version, generation, production window, text, digest, code-point unit and locator intersections. Reuse of production locator code can miss shared implementation errors. Open every distinct returned citation through the authorized preview, checking span/run, actual fragment text, range and first visible region. Preview is bounded and can include adjacent context. Delete one fixture document per format, recheck all references, revoke fixture membership and require denial for the remaining sources. All mutation occurs inside the disposable fixture. Provenance and semantic relevance are independent.
