"""ApiError 信封与异常处理器测试（W1-T00a；不启动 lifespan、不连接 DB）。"""
from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import HTTPException, Request
from pydantic import BaseModel, Field, ValidationError

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.errors import ApiError, ApiErrorBody
from cyberlab.main_api import create_app


class _LoginBody(BaseModel):
    password: str = Field(min_length=20)


def _get(app, path: str) -> httpx.Response:
    async def _run() -> httpx.Response:
        # Starlette 发送 500 响应后会重新抛出异常供服务器记录；测试取已发送的响应。
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.get(path)

    return asyncio.run(_run())


def _post(app, path: str, **kwargs: object) -> httpx.Response:
    async def _run() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.post(path, **kwargs)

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
        raise PlatformError(409, "CONFLICT", "conflict", {"field": "x", "password": "secret", "nested": {"a": 1}})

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


def test_http_exception_404_and_405_return_envelope() -> None:
    app = create_app()
    missing = _get(app, "/missing")
    body = missing.json()["error"]
    assert app.debug is False and missing.status_code == 404 and body["code"] == "NOT_FOUND" and body["details"] == {}

    @app.get("/only-get")
    async def only_get() -> dict[str, bool]:
        return {"ok": True}

    wrong = _post(app, "/only-get")
    assert wrong.status_code == 405 and wrong.json()["error"]["code"] == "METHOD_NOT_ALLOWED"

    @app.get("/limited")
    async def limited() -> None:
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many",
                                         "details": {"retry_after": 30}}, headers={"Retry-After": "30"})
    response = _get(app, "/limited")
    body = response.json()["error"]
    assert response.status_code == 429 and response.headers["Retry-After"] == "30"
    assert body["code"] == "RATE_LIMITED" and body["details"] == {"retry_after": 30}
    assert "secret" not in response.text


def test_validation_error_is_400_and_never_echoes_input(caplog) -> None:  # noqa: ANN001
    app = create_app()
    secret = "s3cr3t-passphrase"

    @app.post("/login")
    async def login(body: _LoginBody) -> dict[str, bool]:
        return {"ok": True}

    response = _post(app, "/login", json={"password": secret})
    body = response.json()["error"]
    assert response.status_code == 400 and body["code"] == "VALIDATION_ERROR"
    assert body["details"] == {"field": "password"}
    assert secret not in response.text and secret not in caplog.text


def test_http_exception_details_filtered_and_unmapped_status_is_500() -> None:
    app = create_app()

    @app.get("/disabled")
    async def disabled() -> None:
        raise HTTPException(403, detail={"code": "USER_DISABLED", "message": "User disabled",
                                         "details": {"reason": "disabled", "nested": {"a": 1}, "token": "secret"}})

    body = _get(app, "/disabled").json()["error"]
    assert body["code"] == "USER_DISABLED" and body["message"] == "User disabled"
    assert body["details"] == {"reason": "disabled"} and "secret" not in str(body)

    @app.get("/teapot")
    async def teapot() -> None:
        raise HTTPException(418, detail="secret-token=abc123")

    response = _get(app, "/teapot")
    body = response.json()["error"]
    assert response.status_code == 500 and body["code"] == "INTERNAL_ERROR" and body["details"] == {}
    assert "secret-token=abc123" not in response.text
