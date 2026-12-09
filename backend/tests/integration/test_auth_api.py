"""auth API 集成测试（W1-T01b；临时库 + cyberlab_api 真实角色）。"""
from __future__ import annotations

import logging
import time
from collections.abc import AsyncIterator
from datetime import datetime

import httpx
import jwt as pyjwt
import pytest
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cyberlab.api import deps
from cyberlab.api.v1 import auth as auth_module
from cyberlab.common.config import ConfigKeyError
from cyberlab.common.db.repositories import DuplicateUsernameError
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import JwtKeyError, create_access_token
from cyberlab.domain.auth.models import UserView
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH, hash_password
from cyberlab.domain.auth.policy import password_change_allowed
from cyberlab.main_api import create_app

PASSWORD, USER_ID, USERNAME, TTL = "S3cret-passphrase!", "usr_t01b", "0000000001", 28800
PASSWORD_HASH = hash_password(PASSWORD)  # 常量：签发 pwd 与 DB 哈希必须同源


class _FakeConfigService:
    def get_int(self, key: str) -> int:
        return TTL


class _MissingJwtTtlConfigService:
    """限流键正常（5/60），auth.jwt_expires_seconds 缺失：模拟不完整配置快照。"""

    _VALUES = {"rate_limit.login_per_minute": 5, "rate_limit.window_seconds": 60}

    def get_int(self, key: str) -> int:
        if key not in self._VALUES:
            raise ConfigKeyError(f"未知配置键: {key}")
        return self._VALUES[key]


@pytest.fixture()
async def auth_api(migrated_database, monkeypatch) -> AsyncIterator[tuple]:
    engine = create_async_engine(migrated_database.role_urls["cyberlab_api"])
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)
    monkeypatch.setattr(deps, "_session_factory", factory)
    app = create_app()
    app.state.config_service = _FakeConfigService()
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, factory, app
    finally:
        await engine.dispose()


async def _seed(factory, *, role: str = "student", status: str = "active", must_change_password: bool = False) -> None:
    async with factory() as session:
        session.add(User(
            user_id=USER_ID, username=USERNAME, password_hash=PASSWORD_HASH, role=role,
            display_name="T01b", status=status, must_change_password=must_change_password,
        ))
        await session.commit()


async def _last_login(factory) -> datetime | None:
    async with factory() as session:
        user = await session.get(User, USER_ID)
        assert user is not None
        return user.last_login_at


async def _login(client, username: str = USERNAME, password: str = PASSWORD) -> httpx.Response:
    return await client.post("/api/v1/auth/login", json={"username": username, "password": password})


def _code(response: httpx.Response) -> str:
    return str(response.json()["error"]["code"])


async def test_login_success(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    assert await _last_login(factory) is None
    response = await _login(client)
    assert response.status_code == 200
    body = response.json()
    assert (body["token_type"], body["expires_in"], body["must_change_password"]) == ("bearer", TTL, False)
    assert body["user"]["username"] == USERNAME and body["user"]["role"] == "student"
    assert "password_hash" not in response.text
    claims = pyjwt.decode(body["access_token"], options={"verify_signature": False})
    assert set(claims) == {"sub", "role", "exp", "jti", "pwd"}
    assert await _last_login(factory) is not None


async def test_login_missing_auth_config_fails_closed(auth_api) -> None:
    """配置缺 auth.jwt_expires_seconds 时登录必须 500，不得退回默认 TTL 签发令牌。"""
    client, factory, app = auth_api
    await _seed(factory)
    app.state.config_service = _MissingJwtTtlConfigService()
    response = await _login(client)
    assert response.status_code == 500 and _code(response) == "INTERNAL_ERROR"
    assert "access_token" not in response.json() and "access_token" not in response.text
    assert await _last_login(factory) is None  # 未签发令牌且登录时间随事务回滚


async def test_login_wrong_password_401_uniform(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    unknown, wrong = await _login(client, "0000000002"), await _login(client, password="wrong-password")
    for response in (unknown, wrong):
        assert response.status_code == 401 and _code(response) == "INVALID_CREDENTIALS"
    assert unknown.json()["error"]["message"] == wrong.json()["error"]["message"]
    assert await _last_login(factory) is None


async def test_login_invalid_format_uniform_401(auth_api, monkeypatch) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    verified: list[str] = []
    real_verify = auth_module.verify_password

    def spy(password_hash: str, password: str) -> bool:
        verified.append(password_hash)
        return real_verify(password_hash, password)

    monkeypatch.setattr(auth_module, "verify_password", spy)
    responses = [await _login(client, bad) for bad in ("abc", "", "1234567890123456")]
    assert all(r.status_code == 401 and _code(r) == "INVALID_CREDENTIALS" for r in responses)
    assert responses[0].json()["error"]["message"] == responses[2].json()["error"]["message"]
    assert verified == [DUMMY_PASSWORD_HASH] * 3  # 每个格式不符输入都走 dummy Argon2
    assert await _last_login(factory) is None


async def test_failed_login_log_masks_username(auth_api, caplog, monkeypatch) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    monkeypatch.setattr(auth_module.logger, "disabled", False)  # alembic fileConfig 会 disable
    caplog.set_level(logging.WARNING)
    await _login(client, password="wrong-password")
    await _login(client, username="abcdef", password="wrong-password")
    assert "<redacted>" in caplog.text
    assert USERNAME not in caplog.text and "abcdef" not in caplog.text
    assert "wrong-password" not in caplog.text


async def test_login_disabled_403_after_password(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory, status="disabled")
    wrong = await _login(client, password="wrong-password")
    assert wrong.status_code == 401 and _code(wrong) == "INVALID_CREDENTIALS"
    good = await _login(client)
    assert good.status_code == 403 and _code(good) == "USER_DISABLED"
    assert await _last_login(factory) is None


async def test_me_uses_db_role(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory, role="student")
    token = create_access_token(USER_ID, "admin", 300, PASSWORD_HASH)  # 令牌内 role 仅展示，不授权
    response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200 and response.json()["role"] == "student"
    assert "password_hash" not in response.text
    assert await _last_login(factory) is None
    none_token = pyjwt.encode(
        {"sub": USER_ID, "role": "student", "exp": int(time.time()) + 60, "jti": "x"}, None,
        algorithm="none")
    cases = ((create_access_token(USER_ID, "student", -1, PASSWORD_HASH), "TOKEN_EXPIRED"),
             (none_token, "UNAUTHENTICATED"), ("not-a-jwt", "UNAUTHENTICATED"))
    for bad_token, code in cases:
        denied = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_token}"})
        assert denied.status_code == 401 and _code(denied) == code


async def test_me_disabled_after_existing_token_403(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    login = await _login(client)
    assert login.status_code == 200
    token = login.json()["access_token"]
    async with factory() as session:
        user = await session.get(User, USER_ID)
        assert user is not None
        user.status = "disabled"
        await session.commit()
    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 403 and _code(me) == "USER_DISABLED"


async def test_password_change_required_blocks_others(auth_api) -> None:
    client, factory, app = auth_api
    await _seed(factory, must_change_password=True)

    @app.get("/api/v1/protected")
    async def protected(user: UserView = Depends(deps.get_current_user)) -> dict[str, bool]:
        return {"ok": True}

    headers = {"Authorization": f"Bearer {create_access_token(USER_ID, 'student', 300, PASSWORD_HASH)}"}
    me = await client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["must_change_password"] is True
    blocked = await client.get("/api/v1/protected", headers=headers)
    assert blocked.status_code == 403 and _code(blocked) == "PASSWORD_CHANGE_REQUIRED"


def test_password_change_allow_list() -> None:
    assert password_change_allowed("/api/v1/auth/me")
    assert password_change_allowed("/api/v1/auth/change-password")
    assert not password_change_allowed("/api/v1/admin/users")


async def test_login_failure_rolls_back_last_login_update(auth_api, monkeypatch) -> None:
    client, factory, _ = auth_api
    await _seed(factory)

    async def fail_after_write(self, user_id: str, at: datetime) -> User:
        user = await self.get_by_id(user_id)
        assert user is not None
        user.last_login_at = at
        await self._session.flush()  # 已写未提交，随后异常必须整体回滚
        raise RuntimeError("simulated commit failure")

    monkeypatch.setattr(auth_module.UsersRepository, "update_last_login", fail_after_write)
    response = await _login(client)
    assert response.status_code == 500 and _code(response) == "INTERNAL_ERROR"
    assert await _last_login(factory) is None


async def test_me_deleted_user_401(auth_api) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    token = (await _login(client)).json()["access_token"]
    async with factory() as session:
        user = await session.get(User, USER_ID)
        assert user is not None
        await session.delete(user)
        await session.commit()
    response = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401 and _code(response) == "UNAUTHENTICATED"


async def test_me_missing_authorization_401(auth_api) -> None:
    client, _, _ = auth_api
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401 and _code(response) == "UNAUTHENTICATED"


class _CommitFailingSession(AsyncSession):
    async def commit(self) -> None:
        raise RuntimeError("simulated commit failure")


async def test_login_commit_failure_returns_500_without_token(auth_api, monkeypatch) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    failing_factory = async_sessionmaker(factory.kw["bind"], class_=_CommitFailingSession)
    monkeypatch.setattr(deps, "_session_factory", failing_factory)
    response = await _login(client)
    assert response.status_code == 500 and _code(response) == "INTERNAL_ERROR"
    assert "access_token" not in response.json() and "access_token" not in response.text


async def test_lifespan_bad_jwt_key_fails_startup(monkeypatch) -> None:
    monkeypatch.setenv("CYBERLAB_JWT_KEY", "short-key")
    app = create_app()
    with pytest.raises(JwtKeyError):
        async with app.router.lifespan_context(app):
            pass


async def test_logs_do_not_contain_password_or_token(auth_api, caplog, monkeypatch) -> None:
    client, factory, _ = auth_api
    await _seed(factory)
    monkeypatch.setattr(auth_module.logger, "disabled", False)  # alembic fileConfig 会 disable
    caplog.set_level(logging.DEBUG)
    token = create_access_token(USER_ID, "student", 300, PASSWORD_HASH)
    await _login(client)
    await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    await _login(client, password="wrong-password")

    async def explode(self, username: str) -> User:
        raise DuplicateUsernameError("duplicate") from RuntimeError(
            f"username={USERNAME} password={PASSWORD}")

    monkeypatch.setattr(auth_module.UsersRepository, "get_by_username", explode)
    failure = await _login(client)
    assert failure.status_code == 500 and _code(failure) == "INTERNAL_ERROR"
    for secret in (PASSWORD, "wrong-password", token, USERNAME):
        assert secret not in caplog.text and secret not in failure.text
