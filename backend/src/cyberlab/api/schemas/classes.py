"""Response contracts for class and member reads (phase2 §3.5)."""

from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import Field, field_validator

from cyberlab.domain.auth.models import ContractModel

ClassStatus = Literal["active", "archived"]
MemberStatus = Literal["active", "removed"]
AssignmentStatus = Literal["draft", "active", "closed"]
T = TypeVar("T")


class Page(ContractModel, Generic[T]):
    items: list[T]
    next_cursor: str | None


def _reject_nul(value: str | None) -> str | None:
    if value is not None and "\0" in value:
        raise ValueError("PostgreSQL text cannot contain NUL")
    return value


class ClassCreateRequest(ContractModel):
    name: str = Field(min_length=1, max_length=128)
    term: str | None = Field(default=None, max_length=32)

    _validate_class_text = field_validator("name", "term")(_reject_nul)


class ClassPatchRequest(ContractModel):
    # Missing name and status are omitted from updates; explicit null is invalid.
    name: str = Field(default_factory=lambda: None, min_length=1, max_length=128)
    term: str | None = Field(default=None, max_length=32)
    status: ClassStatus = Field(default_factory=lambda: None)

    _validate_class_text = field_validator("name", "term")(_reject_nul)


class ClassView(ContractModel):
    class_id: str
    name: str
    teacher_id: str
    term: str | None
    status: ClassStatus
    created_at: datetime
    updated_at: datetime | None


class ClassMemberView(ContractModel):
    class_id: str
    student_id: str
    student_no: str | None
    display_name: str
    status: MemberStatus
    joined_at: datetime
    removed_at: datetime | None


class AssignmentView(ContractModel):
    assignment_id: str
    class_id: str
    scenario_id: str
    assigned_by: str
    title: str | None
    start_at: datetime | None
    due_at: datetime | None
    grading_deadline: datetime | None
    max_attempts: int
    weight_config_id: str | None
    status: AssignmentStatus
    created_at: datetime


class MemberAddRequest(ContractModel):
    student_ids: list[str] = Field(min_length=1)


class MemberImportRowResult(ContractModel):
    row_no: int
    student_no: str
    username: str | None
    status: Literal["created", "added", "skipped", "failed"]
    code: str | None
    message: str | None
    initial_password: str | None = Field(repr=False)


class MemberImportResponse(ContractModel):
    total_rows: int
    created: int
    added: int
    skipped: int
    failed: int
    rows: list[MemberImportRowResult]
