# P2.3b.2 comparative retrieval evidence

The historical P2.3a families are exposed regression data. The new benchmark covers 24 original fictional documents in English and French and 48 questions. Six questions per family include four answerable and two hard unsupported questions. Every split contains four whole families, 24 questions and four source formats. The code verifies source hashes, canonical intervals and exact passage coverage in the actual runtime. The corpus is family-separated and the previously exposed data is distinct.

- [Frozen source manifest](freeze.json) · [Originals and canonical text](corpus.json) · [Question and evidence groups](queries.json)
- [Independent annotation review handoff](annotation-review.md) · [Potentially ambiguous labels](review-notes.md)
- [Historical comparison](historical.json) · [Development-only grid](development.json) · [Selected RRF settings](selected.json)
- [Real CPU-worker contention samples](contention.json)

The scoring unit is a distinct gold evidence group covered by a returned source chunk. Placements of the same evidence in overlapping chunks do not repeat the gain. Alternative source intervals within a group are equivalent. Multi-evidence cases require distinct groups. The returned full chunk around the best dense interval is the evaluated passage. The JSON preserves the matching interval separately. Failures and timeouts have separate status and count as zero gain for answerable cases. Unsupported cases are outside the recall/MRR/nDCG denominator and still report every irrelevant returned result. No unsupported threshold is applied.

Only the development split was executed for the new benchmark. The comparative runner has no fresh held-out command in this checkpoint. The held-out labels and splits require independent review before executing the fixed configuration. The earlier historical split is fully exposed and both of its partitions were rerun with all three methods. [Setup and reproduction](../../../docs/setup.md).
