"""users/system_config 仓储集成测试（W1-T05；临时库 + cyberlab_api 真实角色）。"""
from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from cyberlab.common.db.repositories import (
    DuplicateUsernameError, SystemConfigRepository, UsersRepository,
)
from cyberlab.db.models.users import User


@pytest.fixture()
async def api_session_factory(migrated_database) -> AsyncIterator:
    """cyberlab_api 真实 DSN；业务权限不得用超管/migrate 验证。"""
    engine = create_async_engine(migrated_database.role_urls["cyberlab_api"])
    try:
        yield async_sessionmaker(
            engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
        )
    finally:
        await engine.dispose()


def _user(
    user_id: str, username: str, *, role: str = "student", student_no: str | None = None
) -> User:
    return User(
        user_id=user_id, username=username, password_hash="argon2id$placeholder",
        role=role, display_name=f"Test {user_id}", student_no=student_no,
        must_change_password=True,
    )


async def test_users_crud_no_implicit_commit(api_session_factory) -> None:
    rolled_back = _user("usr_t05_rollback", "rollback_user")
    async with api_session_factory() as session:
        repo = UsersRepository(session)
        assert await repo.add(rolled_back) is rolled_back
        await session.rollback()
    async with api_session_factory() as session:
        assert await UsersRepository(session).get_by_id(rolled_back.user_id) is None

    user = _user("usr_t05_crud", "alice")
    async with api_session_factory() as session:
        await UsersRepository(session).add(user)
        await session.commit()
    at = datetime(2026, 12, 8, 9, 30, tzinfo=timezone.utc)
    async with api_session_factory() as session:
        repo = UsersRepository(session)
        fetched = await repo.get_by_id(user.user_id)
        assert fetched is not None and fetched.username == "alice"
        by_name = await repo.get_by_username("alice")
        assert by_name is not None and by_name.user_id == user.user_id
        assert await repo.get_by_username("Alice") is None
        updated = await repo.update_last_login(user.user_id, at)
        assert updated is not None and updated.last_login_at == at
        assert await repo.update_last_login("usr_t05_missing", at) is None
        changed = await repo.update_password_hash(user.user_id, "hash-1")
        assert changed is not None and changed.must_change_password is True
        cleared = await repo.update_password_hash(
            user.user_id, "hash-2", must_change_password=False
        )
        assert cleared is not None and cleared.password_hash == "hash-2"
        assert cleared.must_change_password is False
        assert await repo.update_password_hash("usr_t05_missing", "hash") is None
        await session.commit()
    async with api_session_factory() as session:
        persisted = await UsersRepository(session).get_by_id(user.user_id)
        assert persisted is not None
        assert persisted.last_login_at == at
        assert persisted.password_hash == "hash-2"
        assert persisted.must_change_password is False


async def test_conditional_password_update_rejects_stale_hash(api_session_factory) -> None:
    user = _user("usr_t02b_stale", "0000000020")
    stale_hash = user.password_hash
    assert stale_hash is not None
    async with api_session_factory() as session:
        repo = UsersRepository(session)
        await repo.add(user)
        assert await repo.update_password_hash_if_current(user.user_id, stale_hash, "current-hash")
        await session.commit()
    async with api_session_factory() as session:
        repo = UsersRepository(session)
        assert await repo.update_password_hash_if_current(
            user.user_id, stale_hash, "rejected-hash", must_change_password=False,
        ) is False
        await session.commit()
    async with api_session_factory() as session:
        persisted = await UsersRepository(session).get_by_id(user.user_id)
        assert persisted is not None
        assert persisted.password_hash == "current-hash"
        assert persisted.must_change_password is True


async def test_system_config_read(api_session_factory) -> None:
    async with api_session_factory() as session:
        repo = SystemConfigRepository(session)
        rows = await repo.get_all()
        assert len(rows) == 41
        jwt = await repo.get("auth.jwt_expires_seconds")
        assert jwt is not None and jwt.config_json == 28800
        assert await repo.get("missing.key") is None


async def test_duplicate_username_maps_to_repository_error(api_session_factory) -> None:
    async with api_session_factory() as session:
        await UsersRepository(session).add(_user("usr_t05_dup_1", "duplicate"))
        await session.commit()
    async with api_session_factory() as session:
        with pytest.raises(DuplicateUsernameError):
            await UsersRepository(session).add(_user("usr_t05_dup_2", "duplicate"))
        await session.rollback()


async def test_other_integrity_error_not_masked(api_session_factory) -> None:
    async with api_session_factory() as session:
        await UsersRepository(session).add(
            _user("usr_t05_no_1", "student_no_1", student_no="S-T05-1")
        )
        await session.commit()
    async with api_session_factory() as session:
        with pytest.raises(IntegrityError) as exc_info:
            await UsersRepository(session).add(
                _user("usr_t05_no_2", "student_no_2", student_no="S-T05-1")
            )
        assert not isinstance(exc_info.value, DuplicateUsernameError)
        await session.rollback()
