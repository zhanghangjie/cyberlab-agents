"""Report generation contracts (§3.5)."""
from pydantic import Field

from cyberlab.api.schemas.sessions import AgentTaskView
from cyberlab.domain.auth.models import ContractModel


class ReportGenerateRequest(ContractModel):
    student_notes: str | None = Field(default=None, max_length=10000)


class ReportTaskResponse(ContractModel):
    report_id: str
    task: AgentTaskView
