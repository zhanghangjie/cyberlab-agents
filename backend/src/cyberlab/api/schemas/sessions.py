"""Session start request and response contracts (phase2 §3.5)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from cyberlab.domain.auth.models import ContractModel


SessionStatus = Literal["provisioning", "active", "completing", "completed", "aborted", "failed"]


class StartSessionRequest(ContractModel):
    assignment_id: str
    client_request_id: str = Field(min_length=8, max_length=64, repr=False)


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
