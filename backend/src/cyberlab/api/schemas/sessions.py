"""Session start request and response contracts (phase2 §3.5)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import Field, ValidationInfo, field_validator, model_validator

from cyberlab.common.instants import input_instant as _list_instant, stored_instant as _instant
from cyberlab.domain.auth.models import ContractModel


SessionStatus = Literal["provisioning", "active", "completing", "completed", "aborted", "failed"]


class StartSessionRequest(ContractModel):
    assignment_id: str
    client_request_id: str = Field(min_length=8, max_length=64, repr=False)


class EndSessionRequest(ContractModel):
    reason: Literal["student_end", "give_up"]


class SessionView(ContractModel):
    session_id: str
    student_id: str
    class_id: str
    assignment_id: str
    scenario_id: str
    scenario_version: int
    attempt_no: int
    status: SessionStatus
    end_reason: Literal["student_end", "give_up", "heartbeat_timeout", "ttl_expired", "sandbox_failed", "admin_reap"] | None
    started_at: datetime | None
    ended_at: datetime | None
    last_heartbeat_at: datetime | None
    score_summary: dict[str, Any] | None
    created_at: datetime


class SandboxEndpoint(ContractModel):
    scheme: Literal["ws", "http"]
    host: str
    port: int
    path: str


class SandboxView(ContractModel):
    sandbox_id: str
    session_id: str
    sandbox_kind: Literal["range", "code_exec"]
    student_id: str
    scenario_id: str
    state: Literal["provisioning", "ready", "running", "stopping", "destroyed", "failed", "orphaned"]
    container_id: str | None
    image_ref: str
    network_name: str
    endpoint: SandboxEndpoint | None
    lease_expires_at: datetime | None
    last_heartbeat_at: datetime | None
    started_at: datetime | None
    destroyed_at: datetime | None
    error_code: str | None
    events_emitted: list[str]
    created_at: datetime


class SessionDetailView(ContractModel):
    session: SessionView
    sandbox: SandboxView | None
    @model_validator(mode="after")
    def _check_projection(self):
        if self.sandbox is not None or self.session.score_summary is not None:
            raise ValueError("Invalid session detail projection")
        return self


class AgentTaskView(ContractModel):
    task_id: str
    status: Literal["queued", "running", "succeeded", "failed", "cancelled"]
    attempts: int
    result: dict[str, Any] | None
    error_code: str | None
    started_at: datetime | None
    finished_at: datetime | None


class StartSessionResponse(ContractModel):
    session: SessionView
    sandbox: SandboxView | None
    task: AgentTaskView | None
    stream_url: str


class LogEntry(ContractModel):
    ts: datetime
    source_ip: str
    method: str
    path: str
    status: int
    ua: str
    bytes: int


class LogDatasetView(ContractModel):
    dataset_id: str
    randomization_seed: str
    variant: str
    fields: list[str]
    entries: list[LogEntry]
    next_cursor: str | None


class SuspiciousSource(ContractModel):
    source_ip: str
    reason: str = Field(min_length=1, max_length=500)


# Only server-side readback of persisted items may use the historical parser.
_STORED_TIMELINE = object()


class TimelineEntry(ContractModel):
    occurred_at: datetime
    source_ip: str
    event_type: str
    description: str = Field(min_length=1, max_length=500)


    @field_validator("occurred_at", mode="before")
    @classmethod
    def validate_timestamp(cls, value, info: ValidationInfo):
        try:
            return _instant(value) if info.context is _STORED_TIMELINE else _list_instant(value)
        except OverflowError:
            raise ValueError from None


class RemediationItem(ContractModel):
    action_code: str
    target: str
    description: str = Field(min_length=1, max_length=500)


class LogAnalysisSubmissionRequest(ContractModel):
    client_seq: int = Field(strict=True, ge=1)
    suspicious_sources: list[SuspiciousSource] = Field(max_length=100)
    timeline: list[TimelineEntry] = Field(max_length=200)
    remediation: list[RemediationItem] = Field(max_length=100)
    notes: str | None = Field(default=None, max_length=5000)


class LogAnalysisSubmissionView(ContractModel):
    submission_id: str
    session_id: str
    sim_run_id: str
    dataset_id: str
    randomization_seed: str
    version: int
    suspicious_sources: list[SuspiciousSource]
    timeline: list[TimelineEntry]
    remediation: list[RemediationItem]
    notes: str | None
    submitted_at: datetime
