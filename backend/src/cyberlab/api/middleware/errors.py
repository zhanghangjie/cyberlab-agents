"""统一异常处理器：PlatformError 与未处理异常返回 ApiError 信封（phase2 §3.2/§3.5）。"""
from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from cyberlab.api.schemas.errors import ApiError, ApiErrorBody

logger = logging.getLogger(__name__)


class PlatformError(Exception):
    """业务异常：携带 HTTP 状态码与 phase2 §3.2 错误码。"""

    def __init__(self, status_code: int, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.status_code, self.code, self.message = status_code, code, message
        self.details: dict[str, Any] = {} if details is None else details


def _request_id(request: Request) -> str:
    """优先用请求域 request_id（中间件填充），否则生成 32 位 hex。"""
    existing = getattr(request.state, "request_id", None)
    return existing if isinstance(existing, str) and re.fullmatch(r"[0-9a-f]{32}", existing) else uuid.uuid4().hex


def _json_error(status_code: int, code: str, message: str, details: dict[str, Any], request_id: str) -> JSONResponse:
    body = ApiError(error=ApiErrorBody(code=code, message=message, details=details, request_id=request_id))
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers={"X-Request-ID": request_id})


async def platform_error_handler(request: Request, exc: PlatformError) -> JSONResponse:
    return _json_error(exc.status_code, exc.code, exc.message, exc.details, _request_id(request))


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    # 仅记录 request_id 与异常类型，避免请求体/凭据/PII 进入日志。
    logger.error("unhandled_exception request_id=%s type=%s", request_id, type(exc).__name__)
    return _json_error(500, "INTERNAL_ERROR", "Internal server error", {}, request_id)
