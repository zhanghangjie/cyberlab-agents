"""R-045 admission inside a caller transaction, without a session HTTP endpoint."""
import asyncio

import pytest
from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from test_admin_quotas import HEADER, settings_api as settings_api
from test_classes import classes_api as classes_api
from test_config_listen import _wait_for

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.common.config import ConfigService
from cyberlab.common.db.repositories.sessions import AdmissionDenied, LogAdmission, admit_log_session, next_attempt_if_capacity
from cyberlab.common.db.repositories.system_config import ConfigConflict
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH

_KEY = "session.max_active_per_student"
_ROWS = text("SELECT session_id, status, attempt_no FROM sessions ORDER BY session_id")
_INSERT = text("""
    INSERT INTO sessions (session_id, student_id, class_id, assignment_id, scenario_id,
                          scenario_version, attempt_no, status)
    VALUES (:sid, :student, 'a', :assignment, 'logs', 1, :attempt, :status)
""")


@pytest.fixture
async def admission(classes_api, migrated_database):
    _, engine, _ = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json)
            VALUES ('logs', 'demo_logs', 'Logs', 'log_analysis', 'published',
                    '{"public":{"dataset":{"dataset_id":"ds_demo"}}}')
        """))
        await conn.execute(text("""
            INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status)
            VALUES ('one', 'a', 'logs', 't1', 'active'), ('two', 'a', 'logs', 't1', 'active')
        """))
    service = ConfigService(migrated_database.role_urls["cyberlab_api"])
    await service.start()
    try:
        yield engine, service
    finally:
        await service.stop()


async def _set_limit(settings_api, value):
    current = await settings_api()
    assert current.status_code == 200
    body = current.json() | {"max_active_sessions_per_student": value}
    saved = await settings_api(method="PUT", versions=current.headers[HEADER], json=body)
    assert saved.status_code == 200 and saved.json() == body


async def _create(db, service, sid, assignment):
    # Simulate the already authorized caller's insert while it still owns the lock.
    attempt = await next_attempt_if_capacity(db, service, "s1", assignment)
    if attempt is not None:
        await db.execute(_INSERT, dict(sid=sid, student="s1", assignment=assignment,
                                       attempt=attempt, status="active"))
    return attempt


async def test_immediate_limit_preserves_existing_sessions(admission, settings_api):
    engine, service = admission
    async with AsyncSession(engine) as db, db.begin():
        assert await _create(db, service, "old1", "one") == 1
        assert await _create(db, service, "old2", "two") == 1
    await _set_limit(settings_api, 1)
    await _wait_for(lambda: service.get_int(_KEY) == 1)
    async with AsyncSession(engine) as db, db.begin():
        assert await _create(db, service, "denied", "one") is None
    async with engine.connect() as reader:
        assert (await reader.execute(_ROWS)).all() == [("old1", "active", 1), ("old2", "active", 1)]
        assert (await reader.execute(text("""
            SELECT event_type, actor_id, visibility FROM events WHERE aggregate_id = :key ORDER BY seq
        """), {"key": _KEY})).all() == [("system.config_revision", "a1", "admin"),
                                        ("system.config_updated", "a1", "admin")]
    await _set_limit(settings_api, 2)
    await _set_limit(settings_api, 3)
    async with AsyncSession(engine) as db, db.begin():
        assert await _create(db, service, "new", "one") == 2


@pytest.mark.parametrize("assignment,rollback,expected", [
    ("one", False, 2), ("two", False, None), ("one", True, 1),
])
async def test_waiter_uses_post_lock_state(admission, settings_api, assignment, rollback, expected):
    engine, service = admission
    async with AsyncSession(engine) as holder, AsyncSession(engine) as waiter, engine.connect() as reader:
        holder_pid = await holder.scalar(text("SELECT pg_backend_pid()"))
        waiter_pid = await waiter.scalar(text("SELECT pg_backend_pid()"))
        assert await _create(holder, service, "first", "one") == 1

        async def compete():
            result = await _create(waiter, service, "second", assignment)
            await waiter.commit()
            return result

        async with asyncio.timeout(8), asyncio.TaskGroup() as group:
            pending = group.create_task(compete())
            while not await reader.scalar(text("SELECT :holder = ANY(pg_blocking_pids(:waiter))"),
                                          {"holder": holder_pid, "waiter": waiter_pid}):
                assert not pending.done()
            if assignment == "two":
                # Commit a tighter limit during the lock wait, with LISTEN offline.
                await service.stop()
                await _set_limit(settings_api, 1)
                assert service.get_int(_KEY) == 2
            assert (await reader.execute(_ROWS)).all() == []
            if rollback:
                await holder.rollback()
            else:
                await holder.commit()
        assert pending.result() == expected
        rows = [] if rollback else [("first", "active", 1)]
        if expected is not None:
            rows.append(("second", "active", expected))
        assert (await reader.execute(_ROWS)).all() == rows


async def test_unaudited_raise_denied_even_after_cache_reload(admission):
    engine, service = admission
    async with AsyncSession(engine) as db, db.begin():
        assert await _create(db, service, "old1", "one") == 1
        assert await _create(db, service, "old2", "two") == 1
    await service.stop()
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE system_config SET config_json='3'::jsonb WHERE config_key=:key"),
                             {"key": _KEY})
    await service.start()
    assert service.get_int(_KEY) == 3
    async with AsyncSession(engine) as db, db.begin():
        with pytest.raises(ConfigConflict):
            await _create(db, service, "denied", "one")
    async with engine.connect() as reader:
        assert (await reader.execute(_ROWS)).all() == [("old1", "active", 1), ("old2", "active", 1)]


async def test_count_only_active_states_and_number_from_all_history(admission):
    engine, service = admission
    async with engine.begin() as writer:
        for i, status in enumerate(("completed", "failed", "aborted"), 1):
            await writer.execute(_INSERT, dict(sid=status, student="s1", assignment="one",
                                               attempt=i, status=status))
        for student, status in (("s1", "provisioning"), ("s2", "active")):
            await writer.execute(_INSERT, dict(sid=status, student=student, assignment="two",
                                               attempt=1, status=status))
    async with AsyncSession(engine) as db, db.begin():
        assert await next_attempt_if_capacity(db, service, "s1", "one") == 4
        await db.execute(_INSERT, dict(sid="last", student="s1", assignment="two",
                                       attempt=2, status="completing"))
        assert await next_attempt_if_capacity(db, service, "s1", "one") is None


async def test_requires_caller_read_committed_transaction(admission):
    engine, service = admission
    async with AsyncSession(engine) as db:
        with pytest.raises(RuntimeError, match="open transaction"):
            await next_attempt_if_capacity(db, service, "s1", "one")
        async with db.begin():
            await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
            with pytest.raises(RuntimeError, match="READ COMMITTED"):
                await next_attempt_if_capacity(db, service, "s1", "one")


async def _admit(db, service, assignment="one", digest="a" * 64, student="s1"):
    token = create_access_token(student, "admin", 300, DUMMY_PASSWORD_HASH)
    request = Request({"type": "http", "path": "/api/v1/sessions",
                       "headers": [(b"authorization", f"Bearer {token}".encode())]})

    async def authenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    actor = await authenticate()
    return await admit_log_session(db, service, actor.user_id, assignment, digest, authenticate)


async def test_replay_precedes_attempt_and_capacity_checks(admission, settings_api):
    engine, service = admission
    await _set_limit(settings_api, 1)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET max_attempts=1"))
        await writer.execute(_INSERT, dict(sid="old", student="s1", assignment="one", attempt=1, status="active"))
        await writer.execute(text("UPDATE sessions SET client_request_digest=repeat('a',64)"))
    async with AsyncSession(engine) as db, db.begin():
        assert (await _admit(db, service)).session_id == "old"
        with pytest.raises(AdmissionDenied, match="IDEMPOTENCY_CONFLICT"):
            await _admit(db, service, "two")
        with pytest.raises(AdmissionDenied, match="ATTEMPT_CONFLICT"):
            await _admit(db, service, digest="b" * 64)
        with pytest.raises(AdmissionDenied, match="QUOTA_EXCEEDED"):
            await _admit(db, service, "two", "b" * 64)
        assert await _admit(db, service, student="s2") == LogAdmission("a", "logs", 1, "ds_demo", 1)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE sessions SET class_id='b'"))
    async with AsyncSession(engine) as db, db.begin():
        with pytest.raises(AdmissionDenied, match="ASSIGNMENT_MISMATCH"):
            await _admit(db, service)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE sessions SET class_id='a', status='completed'"))
        await writer.execute(text("UPDATE assignments SET status='closed' WHERE assignment_id='one'"))
    async with AsyncSession(engine) as db, db.begin():
        with pytest.raises(AdmissionDenied, match="SCENARIO_NOT_ASSIGNED"):
            await _admit(db, service)


async def test_attempt_consumption_is_per_row_with_all_numbers_retained(admission):
    engine, service = admission
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET max_attempts=2"))
        for attempt, status in enumerate(("completed", "failed", "aborted"), 1):
            await writer.execute(_INSERT, dict(sid=status, student="s1", assignment="one",
                                               attempt=attempt, status=status))
        await writer.execute(text("UPDATE sessions SET end_reason='give_up' WHERE status='completed'"))
    async with AsyncSession(engine) as db, db.begin():
        assert (await _admit(db, service)).attempt_no == 4
        await db.execute(_INSERT, dict(sid="last", student="s1", assignment="one", attempt=4, status="completing"))
        with pytest.raises(AdmissionDenied, match="ATTEMPT_CONFLICT"):
            await _admit(db, service)


@pytest.mark.parametrize("revoke,code", [
    ("UPDATE users SET role='teacher' WHERE user_id='s1'", "FORBIDDEN"),
    ("UPDATE users SET password_hash='changed' WHERE user_id='s1'", "UNAUTHENTICATED"),
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", "FORBIDDEN"),
    ("UPDATE classes SET status='archived' WHERE class_id='a'", "SCENARIO_NOT_ASSIGNED"),
    ("UPDATE assignments SET due_at=now() WHERE assignment_id='one'", "SCENARIO_NOT_ASSIGNED"),
    ("UPDATE scenarios SET status='retired' WHERE scenario_id='logs'", "SCENARIO_NOT_ASSIGNED"),
])
async def test_log_admission_rechecks_after_resource_lock_wait(admission, revoke, code):
    engine, service = admission
    async with AsyncSession(engine) as db, db.begin(), engine.connect() as writer:
        pid = await db.scalar(text("SELECT pg_backend_pid()"))
        assert (await writer.execute(text(revoke))).rowcount == 1

        async def check():
            if code == "UNAUTHENTICATED":
                with pytest.raises(PlatformError) as denied:
                    await _admit(db, service)
                assert denied.value.code == code
            else:
                with pytest.raises(AdmissionDenied, match=code):
                    await _admit(db, service)

        async with asyncio.timeout(6), asyncio.TaskGroup() as group:
            pending = group.create_task(check())
            while not await writer.scalar(text("SELECT pg_backend_pid()=ANY(pg_blocking_pids(:pid))"), {"pid": pid}):
                assert not pending.done()
            await writer.commit()
        assert (await writer.execute(_ROWS)).all() == []
