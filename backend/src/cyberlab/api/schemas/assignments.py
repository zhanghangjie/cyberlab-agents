"""Assignment write contracts (phase2 §§3.3.6, 3.5)."""
import re
from datetime import UTC, datetime

from pydantic import Field, field_validator

from cyberlab.api.schemas.classes import AssignmentStatus, _reject_nul
from cyberlab.domain.auth.models import ContractModel


def _utc_time(value: object) -> datetime | None:
    if value is None:
        return None
    # fromisoformat accepts arbitrary separators and normalizes overflowing offset minutes.
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:[.,][0-9]+)?)?"
        r"(?:Z|[+-](?:[01][0-9]|2[0-3]):?[0-5][0-9])", value,
    ):
        raise ValueError("Expected ISO-8601 timestamp with timezone")
    try:
        return datetime.fromisoformat(value).astimezone(UTC)
    except OverflowError:
        raise ValueError("Timestamp out of range") from None


class AssignmentCreateRequest(ContractModel):
    scenario_id: str
    title: str | None = Field(default=None, max_length=128)
    start_at: datetime | None = None
    due_at: datetime | None = None
    grading_deadline: datetime | None = None
    max_attempts: int = Field(default=3, strict=True, ge=1, le=3)

    _title = field_validator("title")(_reject_nul)
    _timestamps = field_validator("start_at", "due_at", "grading_deadline", mode="before")(_utc_time)


class AssignmentPatchRequest(ContractModel):
    title: str | None = Field(default=None, max_length=128)
    start_at: datetime | None = None
    due_at: datetime | None = None
    grading_deadline: datetime | None = None
    max_attempts: int = Field(default_factory=lambda: None, strict=True, ge=1, le=3)
    status: AssignmentStatus = Field(default_factory=lambda: None)

    _title = field_validator("title")(_reject_nul)
    _timestamps = field_validator("start_at", "due_at", "grading_deadline", mode="before")(_utc_time)
