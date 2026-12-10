"""change-password 集成测试（W1-T02/R-034；临时库 + cyberlab_api 真实角色）。"""
from __future__ import annotations
import asyncio
import time
from collections.abc import AsyncIterator
from types import SimpleNamespace
import httpx
import jwt as pyjwt
import pytest
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from cyberlab.api import deps
from cyberlab.api.v1 import auth
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import validate_jwt_key
from cyberlab.domain.auth.models import UserView
from cyberlab.domain.auth.password import hash_password
from cyberlab.main_api import create_app
USER_ID, USERNAME = "usr_t02", "0000000002"
OLD, NEW = "Old-passphrase-1", "New-passphrase-1"
_VALUES = {"rate_limit.login_per_minute": 5, "rate_limit.window_seconds": 60, "auth.jwt_expires_seconds": 28800}
def _config(min_length: int = 8) -> SimpleNamespace:
    return SimpleNamespace(get_int=lambda key: min_length if key == "auth.password_min_length" else _VALUES[key])
@pytest.fixture()
async def api(migrated_database, monkeypatch) -> AsyncIterator[tuple]:
    engine = create_async_engine(migrated_database.role_urls["cyberlab_api"])
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(deps, "_session_factory", factory)
    app = create_app()
    app.state.config_service = _config()
    @app.get("/api/v1/protected")
    async def protected(user: UserView = Depends(deps.get_current_user)) -> dict[str, bool]:
        return {"ok": True}
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, factory, app
    finally:
        await engine.dispose()
async def _seed(factory, *, flag: bool = False, oidc: bool = False) -> None:
    async with factory() as session:
        session.add(User(user_id=USER_ID, username=USERNAME, password_hash=None if oidc else hash_password(OLD), role="student", display_name="T02", status="active", must_change_password=flag, auth_provider="oidc" if oidc else "local"))
        await session.commit()
async def _login(client, password: str = OLD) -> httpx.Response:
    return await client.post("/api/v1/auth/login", json={"username": USERNAME, "password": password})
async def _me(client, token: str) -> httpx.Response:
    return await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
async def _change(client, token: str, new: str = NEW) -> httpx.Response:
    return await client.post("/api/v1/auth/change-password", json={"current_password": OLD, "new_password": new}, headers={"Authorization": f"Bearer {token}"})
def _code(response: httpx.Response) -> str:
    return str(response.json()["error"]["code"])
async def _flag(factory) -> bool:
    async with factory() as session:
        user = await session.get(User, USER_ID)
        return bool(user and user.must_change_password)
async def test_change_password_clears_flag(api) -> None:
    client, factory, _ = api
    await _seed(factory, flag=True)
    token = (await _login(client)).json()["access_token"]
    response = await _change(client, token)
    assert response.status_code == 200 and response.json() == {"changed": True, "must_change_password": False}
    assert "access_token" not in response.text and await _flag(factory) is False
async def test_must_change_password_flow_end_to_end(api) -> None:
    client, factory, _ = api
    await _seed(factory, flag=True)
    token = (await _login(client)).json()["access_token"]
    assert (await _me(client, token)).status_code == 200
    blocked = await client.get("/api/v1/protected", headers={"Authorization": f"Bearer {token}"})
    assert (blocked.status_code, _code(blocked)) == (403, "PASSWORD_CHANGE_REQUIRED")
    assert (await _change(client, token)).status_code == 200
    assert (await _me(client, token)).status_code == 401  # 旧 token 指纹已失效
    new_token = (await _login(client, NEW)).json()["access_token"]
    allowed = await client.get("/api/v1/protected", headers={"Authorization": f"Bearer {new_token}"})
    assert allowed.status_code == 200 and (await _me(client, new_token)).json()["must_change_password"] is False
async def test_change_password_short_password_422(api) -> None:
    client, factory, app = api
    app.state.config_service = _config(min_length=12)
    await _seed(factory)
    token = (await _login(client)).json()["access_token"]
    response = await _change(client, token, new="abcdefgh")  # 模型 ≥8 通过，策略下限 12 拒绝
    assert (response.status_code, _code(response)) == (422, "INVALID_PASSWORD")
    model_short = await _change(client, token, new="short")
    assert (model_short.status_code, _code(model_short)) == (400, "VALIDATION_ERROR")
    assert (await _login(client)).status_code == 200  # 哈希未变
async def test_change_password_invalidates_old_token_401(api) -> None:
    client, factory, _ = api
    await _seed(factory)
    token = (await _login(client)).json()["access_token"]
    assert (await _change(client, token)).status_code == 200
    response = await _me(client, token)
    assert (response.status_code, _code(response)) == (401, "UNAUTHENTICATED")
async def test_new_password_login_succeeds_old_password_fails(api) -> None:
    client, factory, _ = api
    await _seed(factory)
    token = (await _login(client)).json()["access_token"]
    assert (await _change(client, token)).status_code == 200
    old = await _login(client, OLD)
    assert (old.status_code, _code(old)) == (401, "INVALID_CREDENTIALS")
    assert (await _login(client, NEW)).status_code == 200
async def test_me_token_without_pwd_claim_401(api) -> None:
    client, factory, _ = api
    await _seed(factory)
    payload = pyjwt.decode((await _login(client)).json()["access_token"], options={"verify_signature": False})
    del payload["pwd"]
    for claims in (payload, {**payload, "pwd": "0" * 16}):  # 缺失或指纹不匹配
        response = await _me(client, pyjwt.encode(claims, validate_jwt_key(), algorithm="HS256"))
        assert (response.status_code, _code(response)) == (401, "UNAUTHENTICATED")
async def test_change_password_empty_password_hash_401(api) -> None:
    client, factory, _ = api
    await _seed(factory, oidc=True)
    token = pyjwt.encode({"sub": USER_ID, "role": "student", "exp": int(time.time()) + 60, "jti": "x"}, validate_jwt_key(), algorithm="HS256")
    response = await _change(client, token)
    assert (response.status_code, _code(response)) == (401, "INVALID_CREDENTIALS")  # P2-1
async def test_change_password_rate_limit_still_applies(api) -> None:
    client, factory, _ = api
    await _seed(factory)
    token = (await _login(client)).json()["access_token"]
    async def attempt() -> httpx.Response:
        return await client.post("/api/v1/auth/change-password", headers={"Authorization": f"Bearer {token}"},
                                 json={"current_password": "Wrong-passphrase-1", "new_password": NEW})
    for _ in range(5):
        assert (await attempt()).status_code == 401
    blocked = await attempt()
    assert (blocked.status_code, _code(blocked), int(blocked.headers["Retry-After"])) == (429, "RATE_LIMITED", blocked.json()["error"]["details"]["retry_after"])


async def test_concurrent_password_changes_only_one_succeeds(api, monkeypatch) -> None:
    client, factory, _ = api
    await _seed(factory, flag=True)
    token = (await _login(client)).json()["access_token"]
    both_verified = asyncio.Barrier(2)
    hash_password_for_update = auth.hash_password_async

    async def hash_after_both_verified(password: str) -> str:
        # Reaching this point means the request has passed real old-password verification.
        await asyncio.wait_for(both_verified.wait(), timeout=10)
        return await hash_password_for_update(password)

    monkeypatch.setattr(auth, "hash_password_async", hash_after_both_verified)
    passwords = (NEW, "Other-new-passphrase-1")
    responses = await asyncio.gather(*(_change(client, token, password) for password in passwords))
    (accepted, winner), (rejected, loser) = sorted(
        zip(responses, passwords, strict=True), key=lambda attempt: attempt[0].status_code,
    )
    assert (accepted.status_code, rejected.status_code) == (200, 401)
    assert _code(rejected) == "INVALID_CREDENTIALS"
    assert (await _login(client, winner)).status_code == 200
    for invalid_password in (OLD, loser):
        response = await _login(client, invalid_password)
        assert (response.status_code, _code(response)) == (401, "INVALID_CREDENTIALS")
