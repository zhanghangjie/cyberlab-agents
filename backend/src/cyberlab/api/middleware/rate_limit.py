"""登录限流：进程内滑动窗口（phase2 §3.3/§5.11；W1-T06/R-033；v1 单实例，多实例不满足）。"""
from __future__ import annotations

import ipaddress
import logging
import math
import time
from collections import deque
from collections.abc import Callable

from fastapi import HTTPException, Request

from cyberlab.domain.auth.policy import is_valid_login_username

logger = logging.getLogger(__name__)


class SlidingWindowRateLimiter:
    max_keys = 4096  # 单实例 key 上限；满时先 sweep 过期，仍满 fail-closed（多实例不满足）
    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._events: dict[tuple[str, str], deque[float]] = {}

    def check(self, key: tuple[str, str], limit: int, window_seconds: int) -> int:
        now, bucket = self._clock(), self._events.get(key)
        if bucket is None and len(self._events) >= self.max_keys:
            self._sweep(now, window_seconds)
            if len(self._events) >= self.max_keys:
                return max(1, window_seconds)  # fail-closed：sweep 后仍满
        bucket = self._events.setdefault(key, deque())
        while bucket and bucket[0] <= now - window_seconds:
            bucket.popleft()
        if len(bucket) < limit:
            bucket.append(now)
            return 0
        return max(1, math.ceil(bucket[0] + window_seconds - now))

    def reset(self) -> None:
        self._events.clear()

    def _sweep(self, now: float, window_seconds: int) -> None:
        for key, bucket in list(self._events.items()):
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if not bucket:
                del self._events[key]

login_rate_limiter = SlidingWindowRateLimiter()


def client_ip(request: Request) -> str:
    """只信反向代理注入的 X-Real-IP；缺失/非法单桶 unknown；忽略 X-Forwarded-For。"""
    raw = request.headers.get("x-real-ip")
    if raw is None:
        return "unknown"
    try:
        ipaddress.ip_address(raw)
    except ValueError:
        return "unknown"
    return raw


def enforce_password_change_limit(request: Request, user_id: str) -> None:
    """change-password 的旧密码 Argon2 之前调用；key 为用户全局（R-034 D4）。"""
    limit = request.app.state.config_service.get_int("rate_limit.login_per_minute")
    window_seconds = request.app.state.config_service.get_int("rate_limit.window_seconds")
    retry_after = login_rate_limiter.check(("change-password", user_id), limit, window_seconds)
    if retry_after:
        logger.warning("change-password rate limited user_id=%s retry_after=%s", user_id, retry_after)
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many password change attempts", "details": {"retry_after": retry_after}}, headers={"Retry-After": str(retry_after)})


def enforce_login_rate_limit(request: Request, username: str) -> None:
    """login 的 DB 查询与 Argon2 之前调用；超限抛 429 RATE_LIMITED（R-033）。"""
    limit = request.app.state.config_service.get_int("rate_limit.login_per_minute")
    window_seconds = request.app.state.config_service.get_int("rate_limit.window_seconds")
    ip = client_ip(request)
    username_key = username if is_valid_login_username(username) else "<invalid>"  # 非法名共用 per-IP 桶
    retry_after = login_rate_limiter.check((username_key, ip), limit, window_seconds)  # 未超限返回 0
    if retry_after:
        logger.warning("login rate limited username=<redacted> ip=%s retry_after=%s", ip, retry_after)
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many login attempts", "details": {"retry_after": retry_after}}, headers={"Retry-After": str(retry_after)})
