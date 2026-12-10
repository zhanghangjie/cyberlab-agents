"""auth 路由：登录与当前用户（phase2 §3.3:1255-1256；W1-T01b）。

格式不符/账号不存在/密码错误一律 dummy Argon2 + 统一 401；403 USER_DISABLED 仅在
用户名与密码均正确后返回；登录成功同事务更新 last_login_at（§5.19/R-030）。
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.api.deps import get_current_user, get_db_session, to_user_view
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.middleware.rate_limit import enforce_login_rate_limit, enforce_password_change_limit
from cyberlab.common.db.repositories import UsersRepository
from cyberlab.domain.auth.jwt import create_access_token, validate_jwt_key
from cyberlab.domain.auth.models import (
    ChangePasswordRequest, LoginRequest, LoginResponse, PasswordChangeResponse, UserView,
)
# 本地名 verify_password 保持既有 monkeypatch 接口；实现为 async 包装（F2/R-035）。
from cyberlab.domain.auth.password import (
    DUMMY_PASSWORD_HASH, hash_password_async, verify_password_async as verify_password,
)
from cyberlab.domain.auth.policy import is_valid_login_username

logger = logging.getLogger(__name__)
router = APIRouter()
_INVALID_CREDENTIALS = "Invalid username or password"


def _log_failure(request: Request, reason: str) -> None:
    """失败登录只记脱敏用户名与原因码（governance §5.3.5；R-030）。"""
    request_id = getattr(request.state, "request_id", None) or uuid.uuid4().hex
    logger.warning("login failed username=<redacted> reason=%s request_id=%s", reason, request_id)


@router.post("/auth/login", response_model=LoginResponse)
async def login(
    payload: LoginRequest, request: Request,
    session: AsyncSession = Depends(get_db_session, scope="function"),
) -> LoginResponse:
    enforce_login_rate_limit(request, payload.username)
    repository = UsersRepository(session)
    user = (await repository.get_by_username(payload.username)
            if is_valid_login_username(payload.username) else None)
    if user is None or user.password_hash is None:
        await verify_password(DUMMY_PASSWORD_HASH, payload.password)
        _log_failure(request, "invalid_credentials")
        raise PlatformError(401, "INVALID_CREDENTIALS", _INVALID_CREDENTIALS)
    if not await verify_password(user.password_hash, payload.password):
        _log_failure(request, "invalid_credentials")
        raise PlatformError(401, "INVALID_CREDENTIALS", _INVALID_CREDENTIALS)
    if user.status != "active":
        raise PlatformError(403, "USER_DISABLED", "User disabled")
    await repository.update_last_login(user.user_id, datetime.now(timezone.utc))
    expires_in = request.app.state.config_service.get_int("auth.jwt_expires_seconds")
    return LoginResponse(
        access_token=create_access_token(user.user_id, user.role, expires_in, user.password_hash),
        token_type="bearer",
        expires_in=expires_in, must_change_password=user.must_change_password,
        user=to_user_view(user),
    )


@router.get("/auth/me", response_model=UserView)
async def me(user: UserView = Depends(get_current_user)) -> UserView:
    return user


@router.post("/auth/change-password", response_model=PasswordChangeResponse)
async def change_password(
    payload: ChangePasswordRequest, request: Request,
    user: UserView = Depends(get_current_user),
    session: AsyncSession = Depends(get_db_session, scope="function"),
) -> PasswordChangeResponse:
    """改密（§3.3:1264）：旧密码错误 401；新密码策略 422；成功后指纹变化令旧 token 失效。"""
    repository = UsersRepository(session)
    db_user = await repository.get_by_id(user.user_id)
    if db_user is None:
        raise PlatformError(401, "UNAUTHENTICATED", "Authentication required")
    verified_hash = db_user.password_hash
    if verified_hash is None:  # OIDC 用户无本地密码（R-034⑦）
        raise PlatformError(401, "INVALID_CREDENTIALS", "Invalid current password")
    enforce_password_change_limit(request, db_user.user_id)
    if not await verify_password(verified_hash, payload.current_password):
        raise PlatformError(401, "INVALID_CREDENTIALS", "Invalid current password")
    min_length = max(8, request.app.state.config_service.get_int("auth.password_min_length"))
    if len(payload.new_password) < min_length:
        raise PlatformError(422, "INVALID_PASSWORD", "New password does not meet policy",
                            details={"field": "new_password"})
    new_hash = await hash_password_async(payload.new_password)
    changed = await repository.update_password_hash_if_current(
        db_user.user_id, verified_hash, new_hash, must_change_password=False,
    )
    if not changed:
        raise PlatformError(401, "INVALID_CREDENTIALS", "Invalid current password")
    return PasswordChangeResponse(changed=True, must_change_password=False)
