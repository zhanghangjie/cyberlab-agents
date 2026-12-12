"""Response contracts for class and member reads (phase2 §3.5)."""

from datetime import datetime
from typing import Generic, Literal, TypeVar

from cyberlab.domain.auth.models import ContractModel

ClassStatus = Literal["active", "archived"]
MemberStatus = Literal["active", "removed"]
T = TypeVar("T")


class Page(ContractModel, Generic[T]):
    items: list[T]
    next_cursor: str | None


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
