"""统一异常处理器：PlatformError / HTTPException / 参数校验 / 未处理异常返回 ApiError 信封（phase2 §3.2/§3.5）。"""
from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from cyberlab.api.schemas.errors import ApiError, ApiErrorBody

logger = logging.getLogger(__name__)

# phase2 §3.2：仅映射这些状态；其余状态保守 500，绝不透传 detail 原文。
_HTTP_STATUS_CODES: dict[int, str] = {
    401: "UNAUTHENTICATED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED", 429: "RATE_LIMITED",
}
# R-031/R-032：details 仅允许白名单键与标量值，禁止嵌套/原始输入/凭据。
_ALLOWED_DETAIL_KEYS = frozenset({"field", "reason", "retry_after"})
_ALLOWED_DETAIL_TYPES = (str, int, bool, type(None))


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


def _clean_details(details: Any) -> dict[str, Any]:
    """白名单过滤，防止原始输入/嵌套结构/凭据透出（R-031）。"""
    if not isinstance(details, Mapping):
        return {}
    return {k: v for k, v in details.items() if k in _ALLOWED_DETAIL_KEYS and isinstance(v, _ALLOWED_DETAIL_TYPES)}


def _json_error(status_code: int, code: str, message: str, details: dict[str, Any], request_id: str,
                headers: Mapping[str, str] | None = None) -> JSONResponse:
    body = ApiError(error=ApiErrorBody(code=code, message=message, details=details, request_id=request_id))
    return JSONResponse(status_code=status_code, content=body.model_dump(),
                        headers={**(headers or {}), "X-Request-ID": request_id})


async def platform_error_handler(request: Request, exc: PlatformError) -> JSONResponse:
    if (exc.status_code == 429 and exc.code == "QUOTA_EXCEEDED"
            and exc.details == {"scope": "active_sessions"}):
        return _json_error(429, exc.code, exc.message, {"scope": "active_sessions"},
                           _request_id(request), {"Retry-After": "1"})
    return _json_error(exc.status_code, exc.code, exc.message, _clean_details(exc.details), _request_id(request))


def _is_session_or_review_post(request: Request) -> bool:
    path = request.scope["path"]
    return request.method == "POST" and (
        path == "/api/v1/sessions"
        or re.fullmatch(r"/api/v1/evaluations/[^/]+/teacher-review", path) is not None
        or re.fullmatch(r"/api/v1/sessions/[^/]+/(?:log-analysis/submissions|end|reports)", path) is not None
    )


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    """404/405/401/403/429 -> phase2 §3.2；其他状态保守 500，不泄露 detail 原文。"""
    request_id = _request_id(request)
    # FastAPI wraps byte decoding failures before request-model validation.
    if (exc.status_code == 400 and _is_session_or_review_post(request)
            and exc.detail == "There was an error parsing the body"
            and isinstance(exc.__cause__, (ValueError, RecursionError))):
        return _json_error(400, "VALIDATION_ERROR", "Invalid request parameters", {}, request_id)
    code = _HTTP_STATUS_CODES.get(exc.status_code)
    if code is None:
        logger.error("http_exception request_id=%s status=%s", request_id, exc.status_code)
        return _json_error(500, "INTERNAL_ERROR", "Internal server error", {}, request_id)
    detail = exc.detail
    if (isinstance(detail, dict) and isinstance(detail.get("code"), str)
            and isinstance(detail.get("message"), str) and "details" in detail):
        return _json_error(exc.status_code, detail["code"], detail["message"],
                           _clean_details(detail["details"]), request_id, exc.headers)
    return _json_error(exc.status_code, code, code.replace("_", " ").capitalize(), {}, request_id, exc.headers)


async def request_validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """参数非法统一 400 VALIDATION_ERROR；只回显字段名，禁止 input/ctx/原文（R-031）。"""
    request_id = _request_id(request)
    loc = (exc.errors()[0].get("loc") or ()) if exc.errors() else ()
    field = next((p for p in reversed(loc) if isinstance(p, str) and p not in {"body", "query", "path", "header", "cookie"}), None)
    # Extra JSON keys can themselves contain request identifiers or digests.
    if _is_session_or_review_post(request):
        field = None
    logger.warning("request_validation_error request_id=%s field=%s", request_id, field)
    details = {"field": field} if field else {}
    return _json_error(400, "VALIDATION_ERROR", "Invalid request parameters", details, request_id)


async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    # 仅记录 request_id 与异常类型，避免请求体/凭据/PII 进入日志。
    logger.error("unhandled_exception request_id=%s type=%s", request_id, type(exc).__name__)
    return _json_error(500, "INTERNAL_ERROR", "Internal server error", {}, request_id)


def install_error_handlers(application: FastAPI) -> None:
    """统一注册：平台异常与框架异常，最后兜底未处理异常。"""
    application.add_exception_handler(PlatformError, platform_error_handler)
    application.add_exception_handler(StarletteHTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, request_validation_error_handler)
    application.add_exception_handler(Exception, unhandled_exception_handler)
