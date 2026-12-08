"""仓储接口契约（W1-T05；不连接数据库）。"""
from __future__ import annotations

import inspect
from typing import cast

from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.db.repositories import (
    DuplicateUsernameError, SystemConfigRepository, SystemConfigRepositoryProtocol,
    UsersRepository, UsersRepositoryProtocol,
)

USERS_METHODS = {
    "add", "get_by_id", "get_by_username", "update_last_login", "update_password_hash"
}
SYSTEM_CONFIG_METHODS = {"get_all", "get"}


def _assert_interface(protocol: type, implementation: type, methods: set[str]) -> None:
    for name in methods:
        assert name in vars(protocol), f"{protocol.__name__} 缺少 {name}"
        assert inspect.iscoroutinefunction(vars(protocol)[name]), name
        assert inspect.iscoroutinefunction(getattr(implementation, name)), name
    assert not hasattr(implementation, "commit")
    assert not hasattr(implementation, "rollback")
    instance = implementation(cast(AsyncSession, object()))
    assert isinstance(instance, protocol)


def test_users_repository_interface() -> None:
    _assert_interface(UsersRepositoryProtocol, UsersRepository, USERS_METHODS)
    assert issubclass(DuplicateUsernameError, Exception)


def test_system_config_repository_interface() -> None:
    _assert_interface(
        SystemConfigRepositoryProtocol, SystemConfigRepository, SYSTEM_CONFIG_METHODS
    )
