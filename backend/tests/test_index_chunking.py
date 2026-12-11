import math

import pytest
from evidoc.indexing.chunking import IndexFailure, windows
from evidoc.indexing.locators import intersections
from evidoc.indexing.metrics import measure
from evidoc.indexing.search import query_text


@pytest.mark.parametrize("strategy", ["fixed", "source"])
@pytest.mark.parametrize(
    "value", ["", " \n\t", "é e\u0301 😀\n" * 900, "repeat " * 700, "x" * 1048576]
)
def test_windows_are_exact_bounded_and_deterministic(strategy: str, value: str) -> None:
    bounds = [i + 1 for i, c in enumerate(value) if c == "\n"]
    result = windows(value, bounds, strategy)  # type: ignore[arg-type]
    assert result == windows(value, bounds, strategy)  # type: ignore[arg-type]
    assert len(result) <= 1536
    last = -1
    for ordinal, chunk in enumerate(result, 1):
        assert chunk.ordinal == ordinal and last < chunk.start < chunk.end <= len(value)
        assert chunk.end - chunk.start <= 1000 and chunk.text == value[chunk.start : chunk.end]
        assert chunk.text.strip()
        last = chunk.start
    if value.strip():
        assert result[0].start == 0 and result[-1].end == len(value)
        for a, b in zip(result, result[1:], strict=False):
            assert a.end - b.start == 150


def test_repeated_windows_keep_distinct_positions_and_source_boundary_rule() -> None:
    raw = "x" * 2000
    result = windows(raw, [], "fixed")
    assert result[0].text == result[1].text and result[0].start != result[1].start
    chosen = windows(raw, [900, 1800], "source")
    assert chosen[0].end == 900 and chosen[1].start == 750
    assert result[0].end == 1000


@pytest.mark.parametrize("bounds", [[True], [2000], [-1]])
def test_invalid_boundaries_rejected(bounds: list[int]) -> None:
    with pytest.raises(IndexFailure):
        windows("short", bounds, "source")


def test_bounds_and_cancellation_stop_computation() -> None:
    with pytest.raises(IndexFailure):
        windows("x" * 1048577, [], "fixed")
    with pytest.raises(IndexFailure):
        windows("x", [0] * 4098, "source")

    def cancel() -> None:
        raise InterruptedError

    with pytest.raises(InterruptedError):
        windows("x" * 2000, [], "fixed", cancel)


def test_line_byte_and_binary_locators_intersect_without_inventing_byte_clips() -> None:
    span = {
        "canonical_starts": [0, 2, 4, 6],
        "byte_starts": [3, 7, 9, 11],
        "byte_ends": [7, 9, 11, 11],
        "char_count": 6,
        "format_locators": None,
    }
    got = intersections(span, 1, 5)
    assert [
        (location["number"], location["intersection_start"], location["intersection_end"])
        for location in got
    ] == [
        (1, 1, 2),
        (2, 2, 4),
        (3, 4, 5),
    ]
    assert got[0]["original_line_byte_start"] == 3 and got[0]["original_line_byte_end"] == 7
    span["format_locators"] = [
        {"kind": "page", "page": 1, "start": 0, "end": 3},
        {"kind": "page", "page": 2, "start": 3, "end": 6},
    ]
    got = intersections(span, 2, 5)
    assert [
        (
            location["page"],
            location["start"],
            location["end"],
            location["intersection_start"],
            location["intersection_end"],
        )
        for location in got
    ] == [(1, 0, 3, 2, 3), (2, 3, 6, 3, 5)]
    assert all("original_line_byte_start" not in location for location in got)


def test_metrics_match_hand_calculation_and_deduplicate_evidence() -> None:
    value = measure({"a", "b"}, [set(), {"a"}, {"a"}, {"b"}])
    assert value is not None
    assert value["recall@1"] == 0 and value["recall@3"] == 0.5 and value["recall@5"] == 1
    assert value["mrr@10"] == 0.5
    assert value["ndcg@10"] == pytest.approx(
        (1 / math.log2(3) + 1 / math.log2(5)) / (1 + 1 / math.log2(3))
    )
    assert measure(set(), [{"anything"}]) is None
    assert measure({"a"}, []) == {
        "recall@1": 0,
        "recall@3": 0,
        "recall@5": 0,
        "recall@10": 0,
        "mrr@10": 0,
        "ndcg@10": 0,
    }
    overlap = measure({"a", "b"}, [{"a", "b"}, {"b"}])
    assert overlap is not None and overlap["ndcg@10"] <= 1


@pytest.mark.parametrize("value", ["", "x" * 257, "x " * 33, "hello\nworld", "nul\x00query"])
def test_query_bounds(value: str) -> None:
    with pytest.raises(IndexFailure):
        query_text(value)


def test_query_parameter_content_is_preserved_for_native_plain_query() -> None:
    assert query_text("' ; SELECT secret --") == "' ; SELECT secret --"
    assert query_text("   ") == "   "
