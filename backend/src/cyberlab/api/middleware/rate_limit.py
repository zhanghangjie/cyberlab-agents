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

LOGIN_AGGREGATE_PER_IP_PER_WINDOW = 60  # F2：单 IP 登录总尝试量（模块常量，非配置键）
RATE_LIMIT_MAX_KEYS_PER_IP = 64  # F3：单 IP 桶数上限，不淘汰活跃桶


class SlidingWindowRateLimiter:
    """进程内滑动窗口；单 IP 桶数上限；sweep 每窗口至多一次（F3/R-035）。"""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._events: dict[tuple[str, str], deque[float]] = {}
        self._ip_keys: dict[str, set[tuple[str, str]]] = {}
        self._last_sweep: float | None = None

    def check(self, key: tuple[str, str], limit: int, window_seconds: int) -> int:
        now = self._clock()
        if key not in self._events:
            self._maybe_sweep(now, window_seconds)
            ip = key[1]
            self._purge_ip(ip, now, window_seconds)  # 达上限先清该 IP 过期桶，不淘汰活跃桶
            if len(self._ip_keys.get(ip, ())) >= RATE_LIMIT_MAX_KEYS_PER_IP:
                earliest = min(self._events[k][0] for k in self._ip_keys[ip])
                return max(1, math.ceil(earliest + window_seconds - now))
            self._events[key] = deque()
            self._ip_keys.setdefault(ip, set()).add(key)
        bucket = self._events[key]
        while bucket and bucket[0] <= now - window_seconds:
            bucket.popleft()
        if len(bucket) < limit:
            bucket.append(now)
            return 0
        return max(1, math.ceil(bucket[0] + window_seconds - now))

    def reset(self) -> None:
        self._events.clear()
        self._ip_keys.clear()
        self._last_sweep = None

    def _maybe_sweep(self, now: float, window_seconds: int) -> None:
        if self._last_sweep is None or now - self._last_sweep >= window_seconds:
            self._last_sweep = now
            self._sweep(now, window_seconds)

    def _purge_ip(self, ip: str, now: float, window_seconds: int) -> None:
        for key in list(self._ip_keys.get(ip, ())):
            bucket = self._events[key]
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if not bucket:
                del self._events[key]
                self._ip_keys[ip].discard(key)
        if not self._ip_keys.get(ip):
            self._ip_keys.pop(ip, None)

    def _sweep(self, now: float, window_seconds: int) -> None:
        for key, bucket in list(self._events.items()):
            while bucket and bucket[0] <= now - window_seconds:
                bucket.popleft()
            if not bucket:
                del self._events[key]
                self._ip_keys[key[1]].discard(key)
                if not self._ip_keys[key[1]]:
                    del self._ip_keys[key[1]]

login_rate_limiter = SlidingWindowRateLimiter()


def client_ip(request: Request) -> str:
    """只信反向代理注入的 X-Real-IP；去 %zone、IPv4-mapped 归一；缺失/非法单桶 unknown（F12）。"""
    raw = request.headers.get("x-real-ip")
    if raw is None:
        return "unknown"
    try:
        parsed = ipaddress.ip_address(raw.split("%", 1)[0])
    except ValueError:
        return "unknown"
    if isinstance(parsed, ipaddress.IPv6Address) and parsed.ipv4_mapped is not None:
        return str(parsed.ipv4_mapped)
    return str(parsed)


def enforce_password_change_limit(request: Request, user_id: str) -> None:
    """change-password 的旧密码 Argon2 之前调用；key 为用户全局（R-034 D4）。"""
    limit = request.app.state.config_service.get_int("rate_limit.login_per_minute")
    window_seconds = request.app.state.config_service.get_int("rate_limit.window_seconds")
    retry_after = login_rate_limiter.check(("change-password", user_id), limit, window_seconds)
    if retry_after:
        logger.warning("change-password rate limited user_id=%s retry_after=%s", user_id, retry_after)
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many password change attempts", "details": {"retry_after": retry_after}}, headers={"Retry-After": str(retry_after)})


def enforce_login_rate_limit(request: Request, username: str) -> None:
    """login 的 DB 查询与 Argon2 之前调用；先 per-IP 聚合桶再 (username, ip) 桶（F2/R-035）。"""
    limit = request.app.state.config_service.get_int("rate_limit.login_per_minute")
    window_seconds = request.app.state.config_service.get_int("rate_limit.window_seconds")
    ip = client_ip(request)
    retry_after = login_rate_limiter.check(("#login-aggregate", ip), LOGIN_AGGREGATE_PER_IP_PER_WINDOW, window_seconds)
    if not retry_after:  # 聚合桶超限时不创建 (username, ip) 桶（判定先于用户名桶）
        username_key = username if is_valid_login_username(username) else "<invalid>"  # 非法名共用 per-IP 桶
        retry_after = login_rate_limiter.check((username_key, ip), limit, window_seconds)  # 未超限返回 0
    if retry_after:
        logger.warning("login rate limited username=<redacted> ip=%s retry_after=%s", ip, retry_after)
        raise HTTPException(429, detail={"code": "RATE_LIMITED", "message": "Too many login attempts", "details": {"retry_after": retry_after}}, headers={"Retry-After": str(retry_after)})
