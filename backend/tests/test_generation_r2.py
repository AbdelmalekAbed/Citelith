import json

import pytest
from evidoc.generation.direct import verify_direct
from evidoc.generation.native import GenerationError


def answer(claim: str, quote: str) -> str:
    return json.dumps(
        {
            "status": "answered",
            "claims": [{"text": claim, "evidence": [{"evidence_id": "E1", "quote": quote}]}],
        }
    )


@pytest.mark.parametrize(
    ("question", "claim", "quote", "source", "code"),
    (
        ("What is the height?", "It is 18 mm.", "It is 19 mm.", "It is 19 mm.", "field_mismatch"),
        (
            "What is the size of AX-52?",
            "AX-25 is 5 cm.",
            "AX-25 is 5 cm.",
            "AX-25 is 5 cm.",
            "field_mismatch",
        ),
        (
            "What is the size of AX-52?",
            "AX-52 is 5 cm.",
            "AX-25 is 5 cm.",
            "AX-25 is 5 cm.",
            "field_mismatch",
        ),
        (
            "Where is it?",
            "At the desk.",
            "At the desk.",
            "At the desk. At the desk.",
            "citation_range",
        ),
    ),
)
def test_direct_generation_rejects_invalid_fields_or_ranges(
    question: str, claim: str, quote: str, source: str, code: str
) -> None:
    with pytest.raises(GenerationError, match=f"^{code}$"):
        verify_direct(answer(claim, quote), question, [source])


def test_fields_and_unique_citations_do_not_establish_semantic_support() -> None:
    # Both strings share the same amount. Only a semantic assessment spots the swapped operation.
    source = "Replacing a panel costs 12 euros."
    raw = answer("Inspecting a panel costs 12 euros.", source)
    result = verify_direct(raw, "How much does an inspection cost?", [source])
    assert result.status == "answered"
