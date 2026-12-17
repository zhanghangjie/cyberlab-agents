"""API 错误响应信封（phase2 §3.5:1614-1615；字段名/顺序/类型逐字对齐）。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class ApiErrorBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str
    message: str
    details: dict[str, Any]
    request_id: str


class ApiError(BaseModel):
    model_config = ConfigDict(extra="forbid")
    error: ApiErrorBody


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Document explicit route errors and the common client error envelope."""
    # The 4XX fallback prevents FastAPI from documenting its built-in validation
    # response instead of the platform's ApiError.
    return {status: {"model": ApiError} for status in (*statuses, "4XX")}
