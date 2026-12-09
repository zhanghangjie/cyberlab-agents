"""登录限流集成测试：第 6 次 429 在 DB/Argon2 之前（W1-T06/T06b；R-033/R-035）。"""
from __future__ import annotations

import asyncio
import logging
import threading
import time
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cyberlab.api import deps
from cyberlab.api.middleware import rate_limit
from cyberlab.api.middleware.rate_limit import (
    LOGIN_AGGREGATE_PER_IP_PER_WINDOW, RATE_LIMIT_MAX_KEYS_PER_IP, login_rate_limiter,
)
from cyberlab.api.v1 import auth as auth_module
from cyberlab.db.models.users import User
from cyberlab.domain.auth.password import ARGON2_MAX_CONCURRENCY, DUMMY_PASSWORD_HASH, verify_password_async
from cyberlab.main_api import create_app

USERNAME = "0000000001"

@pytest.fixture()
async def api(migrated_database, monkeypatch):
    engine = create_async_engine(migrated_database.role_urls["cyberlab_api"])
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(deps, "_session_factory", factory)
    app = create_app()
    app.state.config_service = SimpleNamespace(get_int=lambda key: 5 if key == "rate_limit.login_per_minute" else 60)
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, factory
    finally:
        await engine.dispose()

async def _login(client, username: str, *, ip: str | None = None, xff: str | None = None):
    headers = ({"X-Real-IP": ip} if ip else {}) | ({"X-Forwarded-For": xff} if xff is not None else {})
    return await client.post("/api/v1/auth/login", json={"username": username, "password": "wrong-password"},
                             headers=headers)

async def _exhaust(client, username: str):
    for _ in range(5):
        assert (await _login(client, username)).status_code == 401
    return await _login(client, username)

async def test_429_retry_after(api) -> None:
    client, _ = api
    blocked = await _exhaust(client, "0000000009")
    error = blocked.json()["error"]
    assert (blocked.status_code, error["code"], error["message"]) == (429, "RATE_LIMITED", "Too many login attempts")
    retry_after = int(blocked.headers["Retry-After"])
    assert retry_after == error["details"]["retry_after"] and 1 <= retry_after <= 60

async def test_rate_limit_before_db_and_argon2(api, monkeypatch) -> None:
    client, _ = api
    calls = {"db": 0, "argon2": 0}

    async def get_by_username(self, username: str):
        calls["db"] += 1
        return None

    async def verify(password_hash: str, password: str) -> bool:
        calls["argon2"] += 1
        return False

    monkeypatch.setattr(auth_module.UsersRepository, "get_by_username", get_by_username)
    monkeypatch.setattr(auth_module, "verify_password", verify)
    for _ in range(5):
        assert (await _login(client, "0000000008")).status_code == 401
    assert calls == {"db": 5, "argon2": 5}
    assert (await _login(client, "0000000008")).status_code == 429
    assert calls == {"db": 5, "argon2": 5}  # 第 6 次未查 DB、未跑 Argon2

async def test_429_does_not_leak_account_existence(api, monkeypatch) -> None:
    client, factory = api
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: 1000.0)
    async with factory() as session:
        session.add(User(user_id="usr_t06", username=USERNAME, password_hash=DUMMY_PASSWORD_HASH, role="student", display_name="T06", status="active"))
        await session.commit()
    existing = await _exhaust(client, USERNAME)  # 存在账号
    missing = await _exhaust(client, "0000000002")  # 不存在账号，独立 key
    results = [(r.status_code, r.json()["error"]["code"], r.json()["error"]["message"],
                r.json()["error"]["details"]["retry_after"], r.headers["Retry-After"])
               for r in (existing, missing)]
    assert results[0] == results[1] == (429, "RATE_LIMITED", "Too many login attempts", 60, "60")

async def test_trusted_proxy_ip_only(api) -> None:
    client, _ = api
    for i in range(5):
        assert (await _login(client, "0000000007", ip="203.0.113.10", xff=f"198.51.100.{i}")).status_code == 401
    assert (await _login(client, "0000000007", ip="203.0.113.10", xff="198.51.100.99")).status_code == 429
    assert (await _login(client, "0000000007", ip="203.0.113.11")).status_code == 401
    for i in range(5):  # 缺失 X-Real-IP 一律 unknown 单桶，不退回客户端可控头
        assert (await _login(client, "0000000007", xff=f"192.0.2.{i}")).status_code == 401
    assert (await _login(client, "0000000007", xff="192.0.2.250")).status_code == 429
    assert (await _login(client, "0000000007", ip="not-an-ip")).status_code == 429  # 非法同 unknown 桶

async def test_rate_limit_logs_mask_username(api, caplog, monkeypatch) -> None:
    client, _ = api
    monkeypatch.setattr(rate_limit.logger, "disabled", False)  # alembic fileConfig 会 disable
    caplog.set_level(logging.WARNING)
    await _exhaust(client, "0000000006")
    assert "<redacted>" in caplog.text and "0000000006" not in caplog.text and "wrong-password" not in caplog.text

async def test_aggregate_bucket_before_username_bucket(api, monkeypatch) -> None:
    client, _ = api
    ip = "198.51.100.77"

    async def fake_verify(password_hash: str, password: str) -> bool:
        return False

    monkeypatch.setattr(auth_module, "verify_password", fake_verify)
    for i in range(LOGIN_AGGREGATE_PER_IP_PER_WINDOW):
        assert (await _login(client, f"{i:010d}", ip=ip)).status_code == 401  # 每个用户名独立桶
    blocked = await _login(client, "9999999999", ip=ip)
    assert (blocked.status_code, blocked.json()["error"]["code"]) == (429, "RATE_LIMITED")
    assert ("9999999999", ip) not in login_rate_limiter._events  # 聚合桶先判，未创建用户名桶

def test_unknown_bucket_does_not_lock_other_ips(monkeypatch) -> None:
    monkeypatch.setattr(login_rate_limiter, "_clock", lambda: 0.0)
    for i in range(RATE_LIMIT_MAX_KEYS_PER_IP):
        assert login_rate_limiter.check((f"{i:010d}", "unknown"), 5, 60) == 0
    assert login_rate_limiter.check(("9999999998", "unknown"), 5, 60) == 60  # unknown 满额
    assert login_rate_limiter.check(("9999999998", "203.0.113.1"), 5, 60) == 0  # 真实 IP 不受影响

async def test_argon2_runs_in_thread_with_bounded_concurrency(monkeypatch) -> None:
    from cyberlab.domain.auth import password as password_module

    monkeypatch.setattr(password_module, "_ARGON2_SEMAPHORE", asyncio.Semaphore(ARGON2_MAX_CONCURRENCY))
    lock = threading.Lock()
    state = {"now": 0, "peak": 0, "threads": set()}

    def fake_verify(password_hash: str, password: str) -> bool:
        with lock:
            state["now"] += 1
            state["peak"] = max(state["peak"], state["now"])
            state["threads"].add(threading.current_thread())
        time.sleep(0.02)
        with lock:
            state["now"] -= 1
        return True

    monkeypatch.setattr(password_module, "verify_password", fake_verify)  # async 包装按名解析同步实现
    assert await asyncio.gather(*(verify_password_async("hash", "pw") for _ in range(12))) == [True] * 12
    assert 2 <= state["peak"] <= ARGON2_MAX_CONCURRENCY  # 结构性证明：峰值 ≤4
    assert threading.main_thread() not in state["threads"]  # Argon2 在默认 executor 线程执行
