"""登录限流单元测试：滑动窗口/冻结时钟/Retry-After/IP 取法（W1-T06/T06b；R-033/R-035）。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from starlette.requests import Request

from cyberlab.api.middleware.rate_limit import (
    LOGIN_AGGREGATE_PER_IP_PER_WINDOW, RATE_LIMIT_MAX_KEYS_PER_IP, SlidingWindowRateLimiter,
    client_ip, enforce_login_rate_limit, login_rate_limiter,
)

KEY = ("0000000001", "192.0.2.1")
CONFIG = SimpleNamespace(get_int=lambda key: 5 if key == "rate_limit.login_per_minute" else 60)


def _request(headers: dict[str, str] | None = None) -> Request:
    # ASGI 约定头名为小写（uvicorn/httpx 均如此）
    return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]})


def _limiter_request(ip: str) -> Request:
    return Request({"type": "http", "app": SimpleNamespace(state=SimpleNamespace(config_service=CONFIG)),
                    "headers": [(b"x-real-ip", ip.encode())]})


def test_sliding_window() -> None:
    now = [1000.0]
    limiter = SlidingWindowRateLimiter(clock=lambda: now[0])
    assert [limiter.check(KEY, 5, 60) for _ in range(5)] == [0] * 5
    assert limiter.check(KEY, 5, 60) == 60  # 冻结时钟：最早一次满 60s 才过期
    now[0] = 1030.0
    assert limiter.check(KEY, 5, 60) == 30
    now[0] = 1060.0  # 窗口滚动，5 个时间戳全部过期
    assert [limiter.check(KEY, 5, 60) for _ in range(5)] == [0] * 5
    assert limiter.check(KEY, 5, 60) == 60
    now[0] = 1070.2
    assert limiter.check(KEY, 5, 60) == 50  # ceil(49.8)
    now[0] = 1119.9
    assert limiter.check(KEY, 5, 60) == 1  # 最小 1


def test_keys_are_independent_and_reset() -> None:
    limiter = SlidingWindowRateLimiter(clock=lambda: 0.0)
    for _ in range(5):
        limiter.check(("u1", "1.1.1.1"), 5, 60)
    assert limiter.check(("u1", "1.1.1.1"), 5, 60) == 60
    for key in (("u2", "1.1.1.1"), ("u1", "2.2.2.2")):
        assert [limiter.check(key, 5, 60) for _ in range(5)] == [0] * 5
    limiter.reset()
    assert limiter.check(("u1", "1.1.1.1"), 5, 60) == 0


def test_trusted_proxy_ip_only() -> None:
    assert client_ip(_request({"X-Real-IP": "203.0.113.9", "X-Forwarded-For": "198.51.100.7"})) == "203.0.113.9"
    # 缺失/非法 X-Real-IP 一律 unknown 单桶；X-Forwarded-For 不参与
    for headers in ({}, {"X-Forwarded-For": "198.51.100.7"}, {"X-Real-IP": "not-an-ip"},
                    {"X-Real-IP": "1.2.3.4:8080"}, {"X-Real-IP": ""}):
        assert client_ip(_request(headers)) == "unknown"


def test_normalize_ipv6_zone_and_ipv4_mapped() -> None:
    assert client_ip(_request({"X-Real-IP": "fe80::1%eth0"})) == "fe80::1"
    assert client_ip(_request({"X-Real-IP": "::ffff:192.0.2.1"})) == "192.0.2.1"
    assert client_ip(_request({"X-Real-IP": "2001:0DB8:0:0:0:0:0:1"})) == "2001:db8::1"
    assert client_ip(_request({"X-Real-IP": "%eth0"})) == "unknown"


def test_per_ip_aggregate_bucket(monkeypatch) -> None:
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: 0.0)
    request = _limiter_request("203.0.113.50")
    for i in range(LOGIN_AGGREGATE_PER_IP_PER_WINDOW):
        enforce_login_rate_limit(request, f"{i:010d}")  # 60 个不同用户名，各自 (username, ip) 桶
    with pytest.raises(HTTPException) as exc:
        enforce_login_rate_limit(request, "9999999999")
    assert (exc.value.status_code, exc.value.detail["details"]["retry_after"]) == (429, 60)
    enforce_login_rate_limit(_limiter_request("203.0.113.51"), "9999999999")  # 其他 IP 不受影响


def test_per_ip_key_cap_and_window_recovery() -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(clock=lambda: now[0])
    for i in range(RATE_LIMIT_MAX_KEYS_PER_IP):
        assert limiter.check((f"u{i}", "203.0.113.5"), 1000, 60) == 0
    assert limiter.check(("new", "203.0.113.5"), 1000, 60) == 60  # 满额只拒该 IP 新 key
    assert len(limiter._events) == RATE_LIMIT_MAX_KEYS_PER_IP  # 不淘汰活跃桶
    assert limiter.check(("u0", "203.0.113.5"), 1000, 60) == 0  # 已有桶仍可用
    assert limiter.check(("new", "198.51.100.9"), 1000, 60) == 0  # 其他 IP 不受影响
    now[0] = 59.9
    assert limiter.check(("new2", "203.0.113.5"), 1000, 60) == 1  # ceil(0.1)
    now[0] = 60.0  # 窗口滚动后自动恢复，不永久 429
    assert limiter.check(("new2", "203.0.113.5"), 1000, 60) == 0


def test_sweep_at_most_once_per_window(monkeypatch) -> None:
    now = [0.0]
    limiter = SlidingWindowRateLimiter(clock=lambda: now[0])
    calls: list[float] = []
    real_sweep = limiter._sweep

    def counting_sweep(at: float, window: int) -> None:
        calls.append(at)
        real_sweep(at, window)

    monkeypatch.setattr(limiter, "_sweep", counting_sweep)
    for i in range(50):
        assert limiter.check((f"u{i}", f"ip{i}"), 5, 60) == 0
    assert len(calls) == 1  # 50 个新 key 只触发一次 sweep
    now[0] = 59.0
    limiter.check(("late", "ip-late"), 5, 60)
    assert len(calls) == 1  # 未满一个窗口不再 sweep
    now[0] = 60.0
    limiter.check(("later", "ip-later"), 5, 60)
    assert len(calls) == 2
