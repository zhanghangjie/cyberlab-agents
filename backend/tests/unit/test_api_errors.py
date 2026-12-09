"""ApiError 信封与异常处理器测试（W1-T00a；不启动 lifespan、不连接 DB）。"""
from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import Request
from pydantic import ValidationError

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.errors import ApiError, ApiErrorBody
from cyberlab.main_api import create_app


def _get(app, path: str) -> httpx.Response:
    async def _run() -> httpx.Response:
        # Starlette 发送 500 响应后会重新抛出异常供服务器记录；测试取已发送的响应。
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path)

    return asyncio.run(_run())


def test_api_error_contract_and_extra_forbidden() -> None:
    error = ApiError(error=ApiErrorBody(code="CONFLICT", message="m", details={"k": 1}, request_id="rid"))
    assert error.model_dump() == {"error": {"code": "CONFLICT", "message": "m", "details": {"k": 1}, "request_id": "rid"}}
    with pytest.raises(ValidationError):
        ApiErrorBody(code="X", message="m", details={}, request_id="r", extra_field=1)


def test_platform_error_returns_envelope_with_status() -> None:
    app = create_app()

    @app.get("/conflict")
    async def conflict() -> None:
        raise PlatformError(409, "CONFLICT", "conflict", {"field": "x"})

    response = _get(app, "/conflict")
    assert response.status_code == 409
    body = response.json()["error"]
    assert set(body) == {"code", "message", "details", "request_id"}
    assert {k: body[k] for k in ("code", "message", "details")} == {
        "code": "CONFLICT", "message": "conflict", "details": {"field": "x"},
    }
    assert body["request_id"] and response.headers["X-Request-ID"] == body["request_id"]


def test_platform_error_uses_request_state_request_id() -> None:
    app = create_app()
    good, invalid = "0123456789abcdef0123456789abcdef", "0123456789ABCDEF0123456789ABCDEF\n"

    @app.get("/stateful")
    async def stateful(request: Request, bad: bool = False) -> None:
        request.state.request_id = invalid if bad else good
        raise PlatformError(403, "FORBIDDEN", "nope")

    body = _get(app, "/stateful").json()["error"]
    assert body == {"code": "FORBIDDEN", "message": "nope", "details": {}, "request_id": good}
    response = _get(app, "/stateful?bad=true")
    body = response.json()["error"]
    assert response.headers["X-Request-ID"] == body["request_id"] != invalid
    assert len(body["request_id"]) == 32 and all(c in "0123456789abcdef" for c in body["request_id"])


def test_unhandled_exception_returns_500_without_exception_text() -> None:
    app = create_app()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("secret-token=abc123")

    response = _get(app, "/boom")
    body = response.json()["error"]
    assert response.status_code == 500 and body["code"] == "INTERNAL_ERROR" and body["details"] == {}
    assert body["request_id"] and response.headers["X-Request-ID"] == body["request_id"]
    assert "secret-token=abc123" not in response.text and "RuntimeError" not in response.text
