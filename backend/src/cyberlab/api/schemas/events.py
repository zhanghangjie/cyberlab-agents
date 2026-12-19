"""History response contract (§3.4, R-117)."""
from datetime import datetime
from typing import Any, Literal

from cyberlab.domain.auth.models import ContractModel


class EventView(ContractModel):
    event_id: str
    seq: int
    event_type: str
    aggregate_type: str
    aggregate_id: str
    session_id: str | None
    actor_id: str | None
    visibility: Literal["student", "teacher", "admin"]
    payload_json: dict[str, Any]
    created_at: datetime
