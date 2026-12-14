"""Transactional log start races on the isolated HTTP application (R-045, R-047)."""
import asyncio

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_classes import classes_api as classes_api
from test_log_session_start import KEY, START, counts, log_api as log_api, set_limit

from cyberlab.api import deps
from cyberlab.api.v1 import sessions
from cyberlab.common.config import ConfigService
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.main_api import create_app


def body(assignment, key=KEY):
    return {"assignment_id": assignment, "client_request_id": key}


async def wait_for_block(reader, holder, lock_type, task):
    blocked = text("""
        SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted AND locktype=:kind
                       AND :holder=ANY(pg_blocking_pids(pid)))
    """)
    while not await reader.scalar(blocked, {"holder": holder, "kind": lock_type}):
        assert not task.done()


@pytest.mark.parametrize("same_key", [True, False])
async def test_same_student_concurrent_http_starts(log_api, monkeypatch, same_key):
    send, engine, (first, second) = log_api
    await set_limit(send, 1)
    pending_commit = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    append = sessions.append_event
    notices = []

    async def pause_before_commit(tx, event):
        seq = await append(tx, event)
        pending_commit.set_result(await tx.scalar(text("SELECT pg_backend_pid()")))
        await release.wait()
        return seq

    monkeypatch.setattr(sessions, "append_event", pause_before_commit)
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    competing = body(first) if same_key else body(second, "another-request")
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.connect() as reader:
        winner = group.create_task(send("POST", START, json=body(first)))
        holder = await pending_commit
        waiter = group.create_task(send("POST", START, json=competing))
        await wait_for_block(reader, holder, "advisory", waiter)
        assert await counts(engine) == (0, 0, 0, 0, 0) and notices == []
        release.set()
    assert winner.result().status_code == 202
    if same_key:
        assert waiter.result().status_code == 202
        assert waiter.result().json() == winner.result().json()
    else:
        result = waiter.result()
        assert result.status_code == 429 and result.headers["Retry-After"] == "1"
        assert result.json()["error"]["code"] == "QUOTA_EXCEEDED"
        assert result.json()["error"]["details"] == {"scope": "active_sessions"}
    assert await counts(engine) == (1, 1, 1, 0, 0) and len(notices) == 1


async def test_replay_from_rebuilt_app_and_pool(log_api, migrated_database, monkeypatch):
    send, engine, keys = log_api
    started = await send("POST", START, json=body(keys[0]))
    assert started.status_code == 202
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE sessions SET last_heartbeat_at=clock_timestamp()"))
    dsn = migrated_database.role_urls["cyberlab_api"]
    pool = create_async_engine(dsn)
    monkeypatch.setattr(deps, "_session_factory", async_sessionmaker(pool))
    notices = []
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    try:
        app = create_app(lambda: ConfigService(dsn))
        token = create_access_token("s1", "student", 300, DUMMY_PASSWORD_HASH)
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            replay = await client.post(START, json=body(keys[0]), headers={"Authorization": f"Bearer {token}"})
        assert replay.status_code == 202
        current = replay.json()["session"]
        assert current["session_id"] == started.json()["session"]["session_id"]
        assert current["last_heartbeat_at"] is not None and current != started.json()["session"]
        assert await counts(pool) == (1, 1, 1, 0, 0) and not notices
    finally:
        await pool.dispose()


@pytest.mark.parametrize("change,status,code", [
    ("UPDATE users SET role='teacher' WHERE user_id='s1'", 403, "FORBIDDEN"),
    ("UPDATE users SET password_hash='changed' WHERE user_id='s1'", 401, "UNAUTHENTICATED"),
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", 403, "FORBIDDEN"),
    ("UPDATE assignments SET status='closed'", 422, "SCENARIO_NOT_ASSIGNED"),
])
async def test_committed_key_rechecks_access_after_wait(log_api, monkeypatch, change, status, code):
    send, engine, keys = log_api
    started = await send("POST", START, json=body(keys[0]))
    assert started.status_code == 202
    notices = []
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as writer:
        holder = await writer.scalar(text("SELECT pg_backend_pid()"))
        assert (await writer.execute(text(change))).rowcount > 0
        replay = group.create_task(send("POST", START, json=body(keys[0])))
        await wait_for_block(writer, holder, "transactionid", replay)
    denied = replay.result()
    assert denied.status_code == status and denied.json()["error"]["code"] == code
    assert started.json()["session"]["session_id"] not in denied.text
    assert await counts(engine) == (1, 1, 1, 0, 0) and not notices


async def test_log_start_rolls_back_after_real_event_insert(log_api, monkeypatch):
    send, engine, keys = log_api
    notices = []
    append = sessions.append_event

    async def fail(tx, event):
        seq = await append(tx, event)
        assert await tx.scalar(text("""
            SELECT count(*) FROM events JOIN sessions USING (session_id)
            JOIN sim_runs USING (session_id) WHERE seq=:seq
        """), {"seq": seq}) == 1
        raise RuntimeError("abort before commit")

    monkeypatch.setattr(bus, "notify_committed", notices.append)
    with monkeypatch.context() as fault:
        fault.setattr(sessions, "append_event", fail)
        with pytest.raises(RuntimeError, match="abort before commit"):
            await send("POST", START, json=body(keys[0]))
    assert await counts(engine) == (0, 0, 0, 0, 0) and not notices
    retried = await send("POST", START, json=body(keys[0]))
    assert retried.status_code == 202 and retried.json()["session"]["attempt_no"] == 1
    assert await counts(engine) == (1, 1, 1, 0, 0) and len(notices) == 1
