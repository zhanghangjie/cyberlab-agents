"""登录限流契约：429 信封与 Retry-After 逐字（R-033；phase2 §3.2/§5.11）。

文件名加 _contract：pytest prepend 模式下不同目录的同名模块会冲突。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from cyberlab.api.middleware import rate_limit
from cyberlab.api.middleware.rate_limit import enforce_login_rate_limit, login_rate_limiter

CONFIG = SimpleNamespace(get_int=lambda key: 5 if key == "rate_limit.login_per_minute" else 60)


def _request(ip: str) -> Request:
    return Request({"type": "http", "app": SimpleNamespace(state=SimpleNamespace(config_service=CONFIG)),
                    "headers": [(b"x-real-ip", ip.encode())]})


def test_429_envelope_and_retry_after(monkeypatch) -> None:
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: 0.0)
    login_rate_limiter.reset()
    request = Request({"type": "http", "app": SimpleNamespace(state=SimpleNamespace(config_service=CONFIG)), "headers": [(b"x-real-ip", b"192.0.2.10")]})
    for _ in range(5):
        enforce_login_rate_limit(request, "0000000001")
    with pytest.raises(HTTPException) as caught:
        enforce_login_rate_limit(request, "0000000001")
    exc = caught.value
    assert (exc.status_code, exc.headers) == (429, {"Retry-After": "60"})
    assert exc.detail == {"code": "RATE_LIMITED", "message": "Too many login attempts",
                          "details": {"retry_after": 60}}


def test_per_ip_cap_contract(monkeypatch) -> None:
    monkeypatch.setattr(rate_limit, "RATE_LIMIT_MAX_KEYS_PER_IP", 3)  # 调小上限测 per-IP 满额
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: 0.0)
    request = _request("192.0.2.11")
    for i in range(5):
        enforce_login_rate_limit(request, f"bad-{i}")  # 非法名共用 per-IP 桶
    with pytest.raises(HTTPException) as caught:
        enforce_login_rate_limit(request, "bad-5")
    enforce_login_rate_limit(request, "0000000001")  # 聚合 + 非法 + 合法 = 3 桶
    with pytest.raises(HTTPException) as capped:
        enforce_login_rate_limit(request, "0000000002")  # 满额只拒该 IP 新 key
    assert (caught.value.status_code, caught.value.detail["code"]) == (429, "RATE_LIMITED")
    assert (capped.value.status_code, capped.value.headers, capped.value.detail["code"]) == (429, {"Retry-After": "60"}, "RATE_LIMITED")
    enforce_login_rate_limit(_request("192.0.2.12"), "0000000002")  # 其他 IP 不受影响
    assert len(login_rate_limiter._events) == 5  # 3 桶未淘汰 + 其他 IP 2 桶
