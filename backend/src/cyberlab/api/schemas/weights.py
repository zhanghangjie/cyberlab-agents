"""Four-dimensional weights (phase2 §3.3.4)."""
import json
import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import AwareDatetime, StrictFloat, field_validator

from cyberlab.domain.auth.models import ContractModel


class WeightSet(ContractModel):
    practical: StrictFloat
    innovation: StrictFloat
    teamwork: StrictFloat
    literacy: StrictFloat


class WeightConfigUpsert(ContractModel):
    config_json: WeightSet
    effective_from: AwareDatetime | None

    @field_validator("effective_from", mode="before")
    @classmethod
    def utc_timestamp(cls, value: object) -> datetime | None:
        if value is None:
            return None
        if not isinstance(value, str) or not re.fullmatch(
            r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}(?::[0-9]{2}(?:[.,][0-9]+)?)?"
            r"(?:Z|[+-](?:[01][0-9]|2[0-3]):?[0-5][0-9])", value,
        ):
            raise ValueError("Expected an ISO timestamp with timezone")
        try:
            return datetime.fromisoformat(value).astimezone(UTC)
        except OverflowError as exc:
            raise ValueError("Invalid UTC timestamp") from exc

    def valid_numbers(self, raw_body: bytes) -> bool:
        # Re-read numeric tokens after shape validation to avoid rounding during JSON float decoding.
        try:
            values = json.loads(raw_body, parse_float=Decimal, parse_int=Decimal, parse_constant=Decimal)["config_json"]
        except InvalidOperation:
            return False
        return all(v.is_finite() and 0 <= v <= 1 and v == v.quantize(Decimal("0.0001"))
                   for v in values.values()) and sum(values.values()) == 1


class WeightConfigView(ContractModel):
    config_json: WeightSet
    effective_from: datetime | None
    weight_config_id: str
    scope: Literal["global", "class"]
    class_id: str | None
    version: int
    is_active: bool
    created_at: datetime
