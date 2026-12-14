"""Evaluation details (phase2 §3.5)."""
from datetime import datetime
from typing import Literal

from cyberlab.api.schemas.weights import WeightSet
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
