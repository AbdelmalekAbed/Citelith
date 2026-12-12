import runpy
from pathlib import Path
from uuid import UUID

import pytest
from evidoc.indexing.retrieval import Fusion, reciprocal_rank


def test_fusion_deduplicates_before_assigning_ranks_and_breaks_ties_stably() -> None:
    first = {"id": UUID(int=1), "document_id": UUID(int=1), "ordinal": 1}
    second = {"id": UUID(int=2), "document_id": UUID(int=2), "ordinal": 1}
    third = {"id": UUID(int=3), "document_id": UUID(int=3), "ordinal": 1}
    hybrid = reciprocal_rank([first, first, second], [second, first, third], 3, Fusion(10, 2))
    assert [row["id"] for row in hybrid] == [first["id"], second["id"]]
    assert [row["score"] for row in hybrid] == [1 / 11 + 1 / 12] * 2


def test_evaluation_does_not_discard_timeouts_or_treat_them_as_empty_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.syspath_prepend(str(Path("scripts").resolve()))
    aggregate = runpy.run_path("scripts/evaluate_retrieval.py")["aggregate"]
    cases = [
        {"status": "searched", "metrics": {"recall@1": 1.0}, "hits": [{}], "latency_ms": 3.0},
        {
            "status": "failed",
            "code": "query_deadline",
            "metrics": {"recall@1": 0.0},
            "hits": [],
            "latency_ms": 1001.0,
        },
        {"status": "searched", "metrics": None, "hits": [], "latency_ms": 4.0},
        {
            "status": "failed",
            "code": "query_inference_deadline",
            "metrics": None,
            "hits": [],
            "latency_ms": 6500.0,
        },
    ]
    result = aggregate(cases)
    assert result["metrics"] == {"recall@1": 0.5}
    assert result["failures"] == result["timeouts"] == 2
    assert result["unsupported_empty"] == 1 and result["unsupported"] == 2
    assert result["p95_ms"] == 6500.0
