"""Public scenario response (phase2 §3.5)."""
from datetime import datetime
from typing import Any, Literal

from cyberlab.domain.auth.models import ContractModel

ScenarioKind = Literal["web_attack", "log_analysis"]
ScenarioStatus = Literal["draft", "published", "retired"]


class ScenarioView(ContractModel):
    scenario_id: str
    code: str
    name: str
    kind: ScenarioKind
    version: int
    status: ScenarioStatus
    public_spec: dict[str, Any]
    target_skills: list[str] | None
    image_ref: str | None
    created_at: datetime
    updated_at: datetime | None
