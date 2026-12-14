"""Administrator configuration payloads (§3.5)."""
from datetime import datetime
from typing import Any, Literal

from pydantic import Field

from cyberlab.domain.auth.models import ContractModel


class SystemConfigRestoreRequest(ContractModel):
    version: int = Field(strict=True, ge=1, le=9007199254740991)


class SystemConfigUpdateRequest(ContractModel):
    config_json: Any


class SystemConfigEntryView(ContractModel):
    config_key: str
    config_json: Any
    effect_scope: Literal["snapshot", "immediate", "next_renew"]
    updated_by: str | None
    updated_at: datetime
