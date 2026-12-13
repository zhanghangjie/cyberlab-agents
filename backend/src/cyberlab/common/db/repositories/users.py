"""users 仓储（phase2 §2.2 表 1；W1-T05）。

调用方负责 commit/rollback；请求级会话归 T01。本仓储只 flush，绝不 commit/rollback，
也不构造 DTO/响应模型。
"""
from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable

from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from cyberlab.db.models.class_members import ClassMember
from cyberlab.db.models.classes import Class
from cyberlab.db.models.users import User

USERNAME_UNIQUE_CONSTRAINT = "ux_users_username"


class DuplicateUsernameError(Exception):
    """``ux_users_username`` 唯一索引冲突；其他 IntegrityError 原样上抛。"""


@runtime_checkable
class UsersRepositoryProtocol(Protocol):
    """users 仓储接口；调用方注入 AsyncSession 并负责事务边界。"""

    async def add(self, user: User) -> User: ...
    async def get_by_id(self, user_id: str) -> User | None: ...
    async def get_by_username(self, username: str) -> User | None: ...
    async def update_last_login(self, user_id: str, at: datetime) -> User | None: ...

    async def update_password_hash(
        self,
        user_id: str,
        password_hash: str,
        *,
        must_change_password: bool | None = None,
    ) -> User | None: ...

    async def update_password_hash_if_current(
        self, user_id: str, expected_hash: str, new_hash: str, *,
        must_change_password: bool | None = None,
    ) -> bool: ...


def _constraint_name(error: IntegrityError) -> str | None:
    """取 PostgreSQL 违反的约束名（asyncpg 驱动异常挂在 ``orig.orig``）。"""
    wrapper = error.orig
    driver_error = getattr(wrapper, "orig", None) or getattr(wrapper, "__cause__", None)
    name = getattr(driver_error, "constraint_name", None)
    return name if isinstance(name, str) else None


class UsersRepository:
    """users 最小 CRUD；``flush`` 后对象可读，提交/回滚由调用方决定。"""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, user: User) -> User:
        """插入并 flush；仅 ``ux_users_username`` 冲突转为 DuplicateUsernameError。"""
        self._session.add(user)
        try:
            await self._session.flush()
        except IntegrityError as error:
            if _constraint_name(error) == USERNAME_UNIQUE_CONSTRAINT:
                raise DuplicateUsernameError("username 唯一约束冲突") from error
            raise
        return user

    async def get_by_id(self, user_id: str) -> User | None:
        return await self._session.get(User, user_id)

    async def get_by_username(self, username: str) -> User | None:
        """精确匹配 ``WHERE username = :username``；不做 lower/casefold。"""
        statement = select(User).where(User.username == username)
        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def update_last_login(self, user_id: str, at: datetime) -> User | None:
        user = await self.get_by_id(user_id)
        if user is None:
            return None
        user.last_login_at = at
        await self._session.flush()
        return user

    async def update_password_hash(
        self,
        user_id: str,
        password_hash: str,
        *,
        must_change_password: bool | None = None,
    ) -> User | None:
        """只改 password_hash 与可选 must_change_password；无 password_changed_at 列。"""
        user = await self.get_by_id(user_id)
        if user is None:
            return None
        user.password_hash = password_hash
        if must_change_password is not None:
            user.must_change_password = must_change_password
        await self._session.flush()
        return user

    async def update_password_hash_if_current(
        self, user_id: str, expected_hash: str, new_hash: str, *,
        must_change_password: bool | None = None,
    ) -> bool:
        """仅在已验证的哈希仍有效时更新，提交由调用方负责。"""
        values: dict[str, str | bool] = {"password_hash": new_hash}
        if must_change_password is not None:
            values["must_change_password"] = must_change_password
        statement = (
            update(User)
            .where(User.user_id == user_id, User.password_hash == expected_hash)
            .values(**values)
            .execution_options(synchronize_session=False)
        )
        result = await self._session.execute(statement)
        return result.rowcount == 1

    async def list_users(self, role: str | None, status: str | None, q: str | None, after: str | None, limit: int):
        query = select(User).options(defer(User.password_hash, raiseload=True))
        if role is not None:
            query = query.where(User.role == role)
        if status is not None:
            query = query.where(User.status == status)
        if after is not None:
            query = query.where(User.user_id > after)
        if q:
            fields = (User.username, User.student_no, User.display_name)
            matches = or_(*(field.icontains(q, autoescape=True) for field in fields))
            query = query.where(False if "\0" in q else matches)
        return (await self._session.scalars(query.order_by(User.user_id).limit(limit))).all()

    async def lock_users(self, *ids: str) -> dict[str, User]:
        statement = (select(User).where(User.user_id.in_(ids)).order_by(User.user_id)
                     .with_for_update().execution_options(populate_existing=True))
        return {user.user_id: user for user in await self._session.scalars(statement)}

    async def save_managed_user(self, user: User) -> bool:
        """False only on identity collision. Caller must abort that transaction."""
        self._session.add(user)
        try:
            await self._session.flush()
        except IntegrityError as exc:
            if _constraint_name(exc) not in (USERNAME_UNIQUE_CONSTRAINT, "ux_users_student_no"):
                raise
            return False
        return True

    async def has_active_assignment(self, user: User) -> bool:
        if user.role == "teacher":
            bound = select(Class.class_id).where(Class.teacher_id == user.user_id, Class.status == "active")
        elif user.role == "student":
            bound = select(ClassMember.class_id).where(
                ClassMember.student_id == user.user_id, ClassMember.status == "active",
            )
        else:
            return False
        return bool(await self._session.scalar(select(bound.exists())))
