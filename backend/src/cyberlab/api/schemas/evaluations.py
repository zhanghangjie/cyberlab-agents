"""Evaluation details (phase2 §3.5)."""
import json
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import Field, StrictFloat, StrictInt

from cyberlab.api.schemas.weights import WeightSet
from cyberlab.common.review_scores import number
from cyberlab.domain.auth.models import ContractModel


class ScoreSet(ContractModel):
    practical: float | None
    innovation: float | None
    teamwork: float | None
    literacy: float | None


class EvaluationView(ContractModel):
    evaluation_id: str
    session_id: str
    student_id: str
    evaluator_teacher_id: str | None
    scores: ScoreSet
    process_penalty: float
    weighted_total: float | None
    weights_snapshot: WeightSet
    comment_text: str
    evidence_refs: list[str]
    missing_evidence: list[str]
    status: Literal["auto_draft", "missing_evidence", "teacher_reviewed", "confirmed", "archived"]
    version: int
    created_at: datetime
    confirmed_at: datetime | None
    degraded: bool


class ManualScores(ContractModel):
    innovation: StrictFloat = Field(ge=0, le=100)
    teamwork: StrictFloat = Field(ge=0, le=100)
    literacy: StrictFloat = Field(ge=0, le=100)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


class TeacherReviewRequest(ContractModel):
    manual_scores: ManualScores
    practical_score: StrictFloat | None = Field(default=None, ge=0, le=100)
    comment_text: str = Field(min_length=1, max_length=2000, strict=True)
    expected_version: StrictInt = Field(ge=1)

    def exact_scores(self, body: bytes):
        # The transport model checks shape. Only the original number tokens feed scoring.
        raw = json.loads(body, parse_float=Decimal, object_pairs_hook=_unique)
        manual = {key: number(value) for key, value in raw["manual_scores"].items()}
        practical = raw.get("practical_score")
        return manual, None if practical is None else number(practical)
