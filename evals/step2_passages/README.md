# Step 2: paragraph and sentence passages

This evaluation compares index profile 1.0.0 (windows of 1,000 characters with an overlap of 150) with profile 2.1.0 (whole sentences, about 400 characters). The embedding model, ranking, fusion and keyword language are the same on both sides. The [passage rules](../../docs/indexing.md#passages) are documented separately.

## Data

- **Development:** Q01 to Q40 of the [P3.2-E set](../p3_2_e/README.md) with their existing annotations. 32 questions have supporting evidence. This set chose the size. Q41 to Q80 were not used.
- **New (supplementary):** [documents.json](documents.json) and [questions.json](questions.json) hold five fictional documents and 28 questions in French and English. They cover Markdown, wrapped text, PDF and DOCX. The questions were written before any result was seen, and no size or rule was chosen with them. Three corrections to the splitter came after the first run, for abbreviations, PDF titles and short headings. The last one is the difference between profiles 2.0.0 and 2.1.0. They did not change the passages of this set. The text of one document, with its evidence quotes, was reworded after a first run, because some phrases were too close to a private example. The tables show the final text. The first run had better numbers for the new passages: Recall@5 stayed at .929 in Semantic and Hybrid search. The difference is one question in each mode, which shows how little this set can decide. Because of this revision it is a supplementary set, not an untouched unseen test.

The documents and the evidence labels were written by the coding agent and have had no independent review. The set is small. One question changes a mean by about 0.04.

## Is the comparison fair?

The same bytes, questions, model and metric serve both sides. The metric accepts a passage only if it contains the whole required evidence. That favours the longer old windows: they contain more text and repeat 15% of it. Five new passages show the reader less than half as much text, so the tables also give the characters read.

Equal scores are ordered by random document identifiers. The first table averages 50 random orders. It uses the real splitter, model, SQL ranking and fusion without the HTTP layer. For the old profile, its Semantic top five equals the recorded P3.3b result on 40 of 40 questions.

Every cell shows before → after.

| Set | Search | Recall@1 | Recall@5 | MRR@5 |
| --- | --- | --- | --- | --- |
| Development | Lexical | .500 → .490 | .631 → .663 | .613 → .611 |
| Development | Semantic | .453 → .516 | .656 → .656 | .594 → .625 |
| Development | Hybrid | .516 → .512 | .656 → .659 | .628 → .633 |
| New | Lexical | .697 → .769 | .893 → **.857** | .777 → .804 |
| New | Semantic | .786 → .821 | .964 → **.929** | .843 → .863 |
| New | Hybrid | .767 → .821 | .929 → **.893** | .839 → .846 |

Both sides use the same 50 random orders of the documents, so every pair is compared under the same tie-breaking.

At an equal amount of text read, development recall rises from .522 to .622 for Lexical, .484 to .656 for Semantic and .531 to .656 for Hybrid. On the new set it rises from .697 to .857, .786 to .929 and .767 to .857. All these values are for the passages of 2.1.0. The reader goes through at most ten ranked results in order and stops after 1,000 characters, inside a passage if necessary. A question's evidence counts only if its whole labelled range was read. Neighbouring passages may complete it together.

**Evidence across two passages does not explain any loss.** All 41 labelled ranges of the development set and all 32 of the new set lie inside a single passage, with the old and the new rules. Accepting evidence completed by several results gives the same Recall@5 everywhere. The losses are ranking losses.

On the development set, Q31 got worse in Semantic search, Q35 in Hybrid, and Q15 and Q35 in Lexical, by MRR. With profile 2.0.0 the Semantic row was .547, .656 and .641. The whole difference is Q31. Its evidence is in the same passage with the same score, .8486. Another passage, whose text did not change either, went from .8485 to .8490 and took first place. The quantized model gives slightly different vectors when a passage is computed with other neighbours. A gain or loss this small on one question means little.

The second table is one run through the real API, worker and database **with the final profile 2.1.0**. The same uploaded documents were searched before and after the upgrade, so both sides share the order of equal scores. It is a single order, so it can differ from the averages above by a question. The two sets were run separately.

| Set | Search | Recall@1 | Recall@5 | MRR@5 | Characters in the top five |
| --- | --- | --- | --- | --- | --- |
| Development | Lexical | .500 → .469 | .625 → .656 | .609 → .600 | 4,357 → 1,588 |
| Development | Semantic | .453 → .516 | .656 → .656 | .594 → .625 | 4,316 → 2,013 |
| Development | Hybrid | .531 → .500 | .656 → .656 | .635 → .625 | 4,374 → 1,732 |
| New | Lexical | .714 → .786 | .893 → **.857** | .789 → .812 | 3,355 → 1,167 |
| New | Semantic | .786 → .821 | .964 → **.929** | .843 → .863 | 4,527 → 1,477 |
| New | Hybrid | .750 → .821 | .929 → **.893** | .830 → .846 | 4,516 → 1,443 |

Questions that got worse in the second table, by MRR: Q15 and Q35 in Lexical, Q31 in Semantic and Q35 in Hybrid on the development set. No question lost its evidence from the top five there. On the new set, P02, P14 and P24 in Lexical, P01, P02, P15 and P24 in Semantic, and P01, P02 and P24 in Hybrid.

**Recall@5 falls by about one question in every mode on the new set.** The target was no loss in any mode, so it was not fully met. The owner's reviewer accepted this as a trade-off, and nothing was tuned to this set afterwards. Its documents are very short. Five long windows covered more than a third of the whole collection, and five short passages cover much less. P15 and P24 are French questions about English text. Why such questions are ranked low is not established. This evaluation compared passage sizes only, not models, query wording or languages.

## Reproduce

Use the recorded disposable database and the browser fixture of the [release guide](../../docs/release-verification.md). Run `load` and the first `search` with the application at `d54654d`, upgrade the database, re-index the documents in the interface, then run the second `search` and `report`. [evaluate.py](evaluate.py) lists the commands. It needs about six minutes per search run.

The scripts of earlier evaluations are unchanged, but the application now indexes with profile 2.1.0. To reproduce their recorded numbers, use the revision that recorded them. The last revision with profile 1.0.0 is `d54654d`.
