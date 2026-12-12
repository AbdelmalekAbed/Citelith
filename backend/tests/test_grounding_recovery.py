import hashlib
import json
from collections import Counter
from collections.abc import Callable, Sequence
from pathlib import Path
from time import monotonic

import pytest
from evidoc.generation.contract import Answer, Claim, Reference, Selection, parse
from evidoc.generation.native import GenerationError
from evidoc.generation.nli import Classified, Pair, Score
from evidoc.generation.recovery import literal_fields, resolve, semantic_check
from evidoc.indexing.chunking import windows


def test_find_verbatim_unicode_with_request_scoped_offsets() -> None:
    excerpt = "Le dépôt ouvre à l’aube."
    reference = Reference(evidence_id="E2", quote="à l’aube")
    span = resolve(reference, ["Autre dossier.", excerpt])
    assert span.evidence_id == "E2"
    assert excerpt[span.start : span.end] == reference.quote


@pytest.mark.parametrize("context", [["Étape une. Étape une."], ["Étape deux."], []])
def test_ambiguous_absent_or_foreign_ranges_fail_closed(context: list[str]) -> None:
    with pytest.raises(GenerationError, match="^citation_range$"):
        resolve(Reference(evidence_id="E1", quote="Étape une."), context)


def test_partial_evidence_has_an_explicit_selection_status() -> None:
    raw = (
        '{"status":"partial_evidence","claims":[{"text":"return location",'
        '"evidence":[{"evidence_id":"E1","quote":"Desk five."}]}]}'
    )
    assert parse(Selection, raw, ["Desk five."]).status == "partial_evidence"


def test_decimal_separator_and_exact_numeric_comparisons() -> None:
    assert literal_fields("À 17:30, compter 2,5 kg et 4 unités.") == {"17:30", "2.5", "4"}
    assert literal_fields("À 17:03, compter 25 kg.") != {"17:30", "2.5"}


def test_acceptance_gold_ranges_and_long_sources() -> None:
    path = Path("evals/p3_1_r/acceptance.json")
    fixture = json.loads(path.read_text())
    assert Counter(row["expected_status"] for row in fixture["questions"]) == {
        "answered": 12,
        "conflicting_evidence": 4,
        "insufficient_evidence": 8,
    }
    assert len({row["family"] for row in fixture["questions"]}) == 8
    contexts = []
    for row in fixture["questions"]:
        contexts.extend(row["context"])
        for interval in row["gold"]:
            source = row["context"][int(interval["evidence_id"][1:]) - 1]
            assert source[interval["start"] : interval["end"]] == interval["quote"]
    for original in fixture["originals"].values():
        text = original["text"]
        choices = windows(text, [], "fixed")
        assert len(choices) >= 2
        start, end = original["selected"]
        assert any(window.start == start and window.end == end for window in choices)
        assert text[start:end] in contexts
        assert hashlib.sha256(text.encode()).hexdigest() == original["sha256"]


class StaticVerifier:
    def __init__(self, scores: Sequence[Score | None]) -> None:
        self.scores = list(scores)
        self.pairs: tuple[Pair, ...] = ()

    def classify(
        self, pairs: Sequence[Pair], deadline: float, check: Callable[[], None]
    ) -> Classified:
        self.pairs = tuple(pairs)
        return Classified(self.scores, 1)


def test_numeric_mismatch_is_withheld_even_if_model_scores_agree() -> None:
    source = "The crate weighs 5 kg."
    assertion = Answer(
        status="answered",
        claims=[
            Claim(
                text="The crate weighs 9 kg.", evidence=[Reference(evidence_id="E1", quote=source)]
            ),
        ],
    )
    verifier = StaticVerifier([Score(0.99, 0.005, 0.005, 18)] * 2)
    status = semantic_check(
        assertion,
        "What does the crate weigh?",
        [source],
        verifier,
        0.98,
        monotonic() + 1,
        lambda: None,
        {},
    )
    assert status == "semantic_validation_failed"


def test_joint_evidence_is_checked_and_uncited_contradiction_is_withheld() -> None:
    sources = [
        "Day shifts are listed in the annex.",
        "The annex lists the Amber team.",
        "The Amber team never works day shifts.",
    ]
    assertion = Answer(
        status="answered",
        claims=[
            Claim(
                text="The Amber team works day shifts.",
                evidence=[
                    Reference(evidence_id="E1", quote=sources[0]),
                    Reference(evidence_id="E2", quote=sources[1]),
                ],
            ),
        ],
    )
    scores = [Score(0.99, 0.005, 0.005, 18)] * 3 + [Score(0.01, 0.01, 0.98, 22)]
    verifier = StaticVerifier(scores)
    status = semantic_check(
        assertion,
        "Who works day shifts?",
        sources,
        verifier,
        0.98,
        monotonic() + 1,
        lambda: None,
        {},
    )
    assert status == "semantic_validation_failed"
    assert verifier.pairs[0][0] == "\n".join(sources[:2])
    assert verifier.pairs[-1][0] == sources[-1]
