"""Evidence-group retrieval metrics with duplicate passage gains suppressed."""

import math
from collections.abc import Sequence


def measure(required: set[str], ranked_groups: Sequence[set[str]]) -> dict[str, float] | None:
    if not required:
        return None
    seen: set[str] = set()
    recalls: dict[str, float] = {}
    first = 0.0
    dcg = 0.0
    for rank in range(1, 11):
        matched = ranked_groups[rank - 1] & required if rank <= len(ranked_groups) else set()
        fresh = matched - seen
        if matched and first == 0:
            first = 1 / rank
        dcg += bool(fresh) / math.log2(rank + 1)
        seen.update(matched)
        if rank in (1, 3, 5, 10):
            recalls[f"recall@{rank}"] = len(seen) / len(required)
    ideal = sum(1 / math.log2(rank + 1) for rank in range(1, min(len(required), 10) + 1))
    return {**recalls, "mrr@10": first, "ndcg@10": dcg / ideal}
