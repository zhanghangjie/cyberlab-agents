"""改密单元：pwd 指纹、策略 422、限流先于 Argon2（W1-T02/R-034；不连接数据库）。"""
from __future__ import annotations
import hashlib
import hmac
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.middleware.rate_limit import enforce_password_change_limit
from cyberlab.api.v1 import auth as auth_module
from cyberlab.domain.auth import jwt as auth_jwt
from cyberlab.domain.auth.models import ChangePasswordRequest
from cyberlab.domain.auth.password import hash_password
USER_ID, OLD, NEW = "usr_t02", "Old-passphrase-1", "New-passphrase-1"
_HASH, _HASH_B = hash_password(OLD), hash_password("Second-passphrase-1")
class _Repo:
    user: SimpleNamespace | None = None
    updated: dict[str, object] | None = None
    def __init__(self, session: object) -> None:
        pass
    async def get_by_id(self, user_id: str) -> SimpleNamespace | None:
        return type(self).user
    async def update_password_hash(self, user_id: str, password_hash: str, *, must_change_password: bool | None = None) -> None:
        type(self).updated = {"user_id": user_id, "password_hash": password_hash}
class _Config:
    min_length = 8
    def get_int(self, key: str) -> int:
        return self.min_length if key == "auth.password_min_length" else {"rate_limit.login_per_minute": 5, "rate_limit.window_seconds": 60}[key]
_CONFIG = _Config()
def _request(ip: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(config_service=_CONFIG)), headers={"x-real-ip": ip} if ip else {})
async def _call(current: str = OLD, new: str = NEW) -> object:
    return await auth_module.change_password(ChangePasswordRequest(current_password=current, new_password=new), _request(), SimpleNamespace(user_id=USER_ID), object())
@pytest.fixture(autouse=True)
def _repo(monkeypatch):
    _Repo.user, _Repo.updated, _CONFIG.min_length = SimpleNamespace(user_id=USER_ID, password_hash=_HASH), None, 8
    monkeypatch.setattr(auth_module, "UsersRepository", _Repo)
async def test_old_password_wrong_401() -> None:
    with pytest.raises(PlatformError) as exc:
        await _call(current="wrong-password")
    assert (exc.value.status_code, exc.value.code) == (401, "INVALID_CREDENTIALS") and _Repo.updated is None
async def test_new_password_policy_422() -> None:
    _CONFIG.min_length = 12
    with pytest.raises(PlatformError) as exc:
        await _call(new="abcdefgh")  # 模型 ≥8 通过，应用层下限 12 拒绝
    assert (exc.value.status_code, exc.value.code) == (422, "INVALID_PASSWORD") and _Repo.updated is None
async def test_rate_limit_429_retry_after() -> None:
    for _ in range(5):
        with pytest.raises(PlatformError):
            await _call(current="wrong-password")
    with pytest.raises(HTTPException) as exc:
        await _call(current="wrong-password")
    error, retry_after = exc.value, int(exc.value.headers["Retry-After"])
    assert (error.status_code, error.detail["code"]) == (429, "RATE_LIMITED")
    assert retry_after == error.detail["details"]["retry_after"] and 1 <= retry_after <= 60
async def test_rate_limit_before_old_password_argon2(monkeypatch) -> None:
    calls = {"argon2": 0}
    real_verify = auth_module.verify_password
    def spy(password_hash: str, password: str) -> bool:
        calls["argon2"] += 1
        return real_verify(password_hash, password)
    monkeypatch.setattr(auth_module, "verify_password", spy)
    for _ in range(5):
        with pytest.raises(PlatformError):
            await _call(current="wrong-password")
    assert calls == {"argon2": 5}
    with pytest.raises(HTTPException):
        await _call(current="wrong-password")
    assert calls == {"argon2": 5}  # 命中限流后不再跑 Argon2
def test_rate_limit_not_bypassed_by_ip_change() -> None:
    for i in range(5):
        enforce_password_change_limit(_request(f"203.0.113.{i}"), USER_ID)
    with pytest.raises(HTTPException) as exc:
        enforce_password_change_limit(_request("198.51.100.99"), USER_ID)
    assert exc.value.detail["code"] == "RATE_LIMITED"  # key 为用户全局，与 IP 无关
def test_pwd_claim_bound_to_password_hash() -> None:
    payload = auth_jwt.decode_access_token(auth_jwt.create_access_token(USER_ID, "student", 60, _HASH))
    expected = hmac.new(auth_jwt.validate_jwt_key().encode(), _HASH.encode(), hashlib.sha256).hexdigest()[:16]
    assert payload["pwd"] == expected and len(str(payload["pwd"])) == 16
    other = auth_jwt.decode_access_token(auth_jwt.create_access_token(USER_ID, "student", 60, _HASH_B))
    assert other["pwd"] != payload["pwd"] and auth_jwt.password_fingerprint_matches(payload["pwd"], _HASH)
    assert not auth_jwt.password_fingerprint_matches(payload["pwd"], _HASH_B) and not auth_jwt.password_fingerprint_matches(None, _HASH)
    assert not auth_jwt.password_fingerprint_matches("é" * 16, _HASH)  # 非 ASCII claim 不得触发 500
