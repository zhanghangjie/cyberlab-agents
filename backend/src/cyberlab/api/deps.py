"""请求级依赖：会话事务边界、Bearer 鉴权、每请求 DB 回查（phase2 §0.1/§5.14；W1-T01b）。"""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.common.db.repositories import UsersRepository
from cyberlab.common.db.repositories.evaluation_read import begin_snapshot
from cyberlab.db.models.users import User
from cyberlab.db.session import SessionFactory
from cyberlab.domain.auth.jwt import TokenError, decode_access_token, password_fingerprint_matches
from cyberlab.domain.auth.models import UserView
from cyberlab.domain.auth.policy import password_change_allowed

_bearer = HTTPBearer(auto_error=False)
# 测试可替换为临时库工厂；生产使用 db.session.SessionFactory。
_session_factory: async_sessionmaker[AsyncSession] = SessionFactory


async def get_db_session() -> AsyncIterator[AsyncSession]:
    """请求级会话（R-030）：成功 commit，异常 rollback，失败不留半写状态。"""
    async with _session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise
        else:
            await session.commit()


def to_user_view(user: User) -> UserView:
    return UserView.model_validate(user, from_attributes=True)


async def get_current_user(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_db_session, scope="function"),
) -> UserView:
    """解析 Bearer JWT 后回查 DB 的 status/role；授权只用 DB 值（B-08）。"""
    return await _authenticated_user(request, credentials, session, snapshot=False)


async def get_snapshot_user(
    request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_db_session, scope="function"),
) -> UserView:
    """Authenticate and read history under the same read-only snapshot."""
    return await _authenticated_user(request, credentials, session, snapshot=True)


SnapshotUser = Annotated[UserView, Depends(get_snapshot_user)]


async def _authenticated_user(
    request: Request, credentials: HTTPAuthorizationCredentials | None, session: AsyncSession, *, snapshot: bool,
) -> UserView:
    if credentials is None:
        raise PlatformError(401, "UNAUTHENTICATED", "Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except TokenError as exc:
        raise PlatformError(401, exc.code, "Authentication failed") from None
    if snapshot:
        await begin_snapshot(session)
    user = await UsersRepository(session).get_by_id(str(payload["sub"]))
    if user is None:
        raise PlatformError(401, "UNAUTHENTICATED", "Authentication required")
    if user.status != "active":
        raise PlatformError(403, "USER_DISABLED", "User disabled")
    if user.password_hash is not None and not password_fingerprint_matches(
            payload.get("pwd"), user.password_hash):
        raise PlatformError(401, "UNAUTHENTICATED", "Authentication failed")  # 改密后旧 token 立即失效
    view = to_user_view(user)
    if view.must_change_password and not password_change_allowed(request.url.path):
        raise PlatformError(403, "PASSWORD_CHANGE_REQUIRED", "Password change required")
    return view
