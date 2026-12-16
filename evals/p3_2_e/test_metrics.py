from math import log2

import pytest
from freeze import audit, separate, verify_span
from metrics import Row, bootstrap, score


def piece(a: int, grade: int = 3) -> Row:
    return dict(start=a, end=a + 4, document="demo", grade=grade, score=1)


def run(groups: list[list[Row]], hits: list[Row], status: str = "ok") -> Row:
    result: Row = score(
        dict(groups=groups, distractors=[piece(30, 1)]), dict(hits=hits, status=status)
    )["metrics"]
    return result


def test_perfect() -> None:
    x = run([[piece(3)]], [piece(3)])
    assert x["recall1"] == x["ndcg5"] == x["mrr5"] == x["hit5"] == x["complete5"] == 1
    assert x["precision5"] == 0.2


def test_wrong() -> None:
    x = run([[piece(3)]], [piece(30)])
    assert x["recall5"] == x["ndcg5"] == 0 and x["distractor"] == 1


def test_empty() -> None:
    x = run([[piece(3)]], [])
    assert x["failure"] == x["count"] == x["complete5"] == 0 and x["zero"] == 1


def test_partial() -> None:
    x = run([[piece(3)], [piece(8)]], [piece(8)])
    assert x["mean_coverage5"] == 0.5 and x["complete5"] == 0 and x["hit5"] == 1


def test_required() -> None:
    x = run([[piece(3)], [piece(8)]], [piece(8), piece(11), piece(3)])
    assert x["recall1"] == 0.5 and x["recall3"] == x["complete5"] == 1 and x["precision5"] == 0.4


def test_alternative() -> None:
    x = run([[piece(3), piece(8)]], [piece(8), piece(3)])
    assert x["complete5"] == 1 and x["ndcg5"] == 1 and x["precision5"] == 0.2


def test_overlap() -> None:
    x = run([[piece(3)], [piece(18)]], [dict(piece(0), end=8), dict(piece(2), end=14)])
    assert x["duplicates"] == x["overlaps"] == 1 and x["precision5"] == 0.2 and x["recall5"] == 0.5


def test_graded() -> None:
    x = run([[piece(3, 2)], [piece(8)]], [piece(3), piece(8)])
    assert x["ndcg5"] == pytest.approx((3 + 7 / log2(3)) / (7 + 3 / log2(3)))


def test_unsupported() -> None:
    x = run([], [piece(30)])
    assert "recall5" not in x and x["distractor_passages"] == 1


def test_production_tie_order() -> None:
    x = run([[piece(3)]], [piece(2), piece(3)])
    assert x["mrr5"] == 0.5 and x["ndcg5"] == pytest.approx(1 / log2(3))


@pytest.mark.parametrize("status", ["failure", "timeout"])
def test_failure(status: str) -> None:
    x = run([[piece(3)]], [], status)
    assert x["failure"] == 1 and x["timeout"] == int(status == "timeout")
    assert x["zero"] == x["recall5"] == 0


def test_paired_clusters() -> None:
    pairs = [("a", 1.0, 0.0), ("a", 0.0, 1.0), ("b", 1.0, 0.0)]
    assert bootstrap(pairs) == bootstrap(pairs[::-1])
    assert bootstrap(pairs)["ci95"] == [0, 1]
    assert bootstrap(pairs)["delta"] == 1 / 3


@pytest.mark.parametrize("start", [-1, 2, 4])
def test_offset(start: int) -> None:
    with pytest.raises(AssertionError):
        verify_span(dict(piece(start), text="abcd"), dict(text="abcd"))


def test_family_and_duplicate_guard() -> None:
    with pytest.raises(AssertionError):
        separate(dict(family="a", query="Who?"), dict(family="a", query="When?"))
    with pytest.raises(AssertionError):
        separate(
            dict(family="a", query="Which reference 8?"),
            dict(family="b", query="Which reference 9?"),
        )


def test_frozen_ranges_and_partitions() -> None:
    assert audit()["documents"] == 30
