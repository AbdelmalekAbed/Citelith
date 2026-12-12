"""Small bounded model response contract. Structural validity is separate from support."""

from collections.abc import Sequence
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from evidoc.generation.native import GenerationError


class Reference(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    evidence_id: str = Field(pattern=r"^E[1-5]$")
    quote: str = Field(min_length=1, max_length=1000)


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    text: str = Field(min_length=1, max_length=400)
    evidence: Annotated[list[Reference], Field(min_length=1, max_length=2)]


class Claims(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    claims: Annotated[list[Claim], Field(max_length=3)]


class Answer(Claims):
    status: Literal["answered", "conflicting_evidence", "insufficient_evidence"]


class Selection(Claims):
    status: Literal["answered", "conflicting_evidence", "insufficient_evidence", "partial_evidence"]


def validate_claims(answer: Answer | Selection, evidence: Sequence[str]) -> None:
    if answer.status == "insufficient_evidence":
        if answer.claims:
            raise GenerationError("generation_validation")
        return
    if not answer.claims or (answer.status == "conflicting_evidence" and len(answer.claims) < 2):
        raise GenerationError("generation_validation")
    candidates = {f"E{i}": text for i, text in enumerate(evidence, 1)}
    for claim in answer.claims:
        if not claim.text.strip():
            raise GenerationError("generation_validation")
        for reference in claim.evidence:
            if not reference.quote.strip() or reference.quote not in candidates.get(
                reference.evidence_id, ""
            ):
                raise GenerationError("generation_validation")


def parse[Result: (Answer, Selection)](
    schema: type[Result], raw: str, evidence: Sequence[str]
) -> Result:
    try:
        value = schema.model_validate_json(raw)
    except ValidationError:
        raise GenerationError("generation_validation") from None
    validate_claims(value, evidence)
    return value


def validate(raw: str, evidence: Sequence[str]) -> Answer:
    return parse(Answer, raw, evidence)
