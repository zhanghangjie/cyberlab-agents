"""登录限流契约：429 信封与 Retry-After 逐字（R-033；phase2 §3.2/§5.11）。

文件名加 _contract：pytest prepend 模式下不同目录的同名模块会冲突。
"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from cyberlab.api.middleware.rate_limit import enforce_login_rate_limit, login_rate_limiter

CONFIG = SimpleNamespace(get_int=lambda key: 5 if key == "rate_limit.login_per_minute" else 60)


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


def test_invalid_usernames_share_one_per_ip_bucket(monkeypatch) -> None:
    request = Request({"type": "http", "app": SimpleNamespace(state=SimpleNamespace(config_service=CONFIG)), "headers": [(b"x-real-ip", b"192.0.2.11")]})
    monkeypatch.setattr(login_rate_limiter, "max_keys", 2)  # 调小上限以测 fail-closed
    for i in range(5):
        enforce_login_rate_limit(request, f"bad-{i}")
    with pytest.raises(HTTPException) as caught:
        enforce_login_rate_limit(request, "bad-5")
    enforce_login_rate_limit(request, "0000000001")  # 合法 username 独立 key，不被 invalid 桶阻塞
    with pytest.raises(HTTPException) as capped:
        enforce_login_rate_limit(request, "0000000002")  # 新 key 达上限且无过期：fail-closed
    assert (caught.value.status_code, capped.value.status_code, len(login_rate_limiter._events)) == (429, 429, 2)
