"""Exact JSON numbers for PostgreSQL JSONB, event payloads and wire responses."""
import json
from decimal import Decimal

from .validation import InvalidConfig


def decode(raw: str):
    return json.loads(raw, parse_float=Decimal)


def encode(value) -> str:
    if isinstance(value, Decimal):
        if not value.is_finite() or value.as_tuple().exponent < -16383 or value.adjusted() >= 131072:
            raise InvalidConfig("Number outside JSONB range")
        return format(value, "f")
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise InvalidConfig("Invalid object key")
        return "{" + ",".join(encode(k) + ":" + encode(value[k]) for k in sorted(value)) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(encode, value)) + "]"
    return json.dumps(value, ensure_ascii=False, allow_nan=False)
