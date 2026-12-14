"""Report generation contracts (§3.5)."""
from datetime import datetime
from typing import Literal

from pydantic import Field

from cyberlab.api.schemas.sessions import AgentTaskView
from cyberlab.domain.auth.models import ContractModel


class ReportGenerateRequest(ContractModel):
    student_notes: str | None = Field(default=None, max_length=10000)


class ReportTaskResponse(ContractModel):
    report_id: str
    task: AgentTaskView


class ReportSection(ContractModel):
    heading: str
    source_refs: list[str]


class ReportView(ContractModel):
    report_id: str
    session_id: str
    evaluation_id: str
    student_id: str
    version: int
    report_status: Literal["draft", "student_confirmed", "teacher_reviewed", "archived"]
    markdown_text: str
    sections: list[ReportSection]
    student_notes: str | None
    teacher_comment: str | None
    missing_evidence: list[str]
    degraded: bool
    archived_at: datetime | None
    created_at: datetime
