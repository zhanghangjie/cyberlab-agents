"""登录限流单元测试：滑动窗口/冻结时钟/Retry-After/IP 取法（W1-T06；R-033）。"""
from __future__ import annotations

from starlette.requests import Request

from cyberlab.api.middleware.rate_limit import SlidingWindowRateLimiter, client_ip

KEY = ("0000000001", "192.0.2.1")


def _request(headers: dict[str, str] | None = None) -> Request:
    # ASGI 约定头名为小写（uvicorn/httpx 均如此）
    return Request({"type": "http", "headers": [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]})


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
