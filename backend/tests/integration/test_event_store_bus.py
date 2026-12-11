import asyncio
from contextlib import AsyncExitStack
from time import perf_counter
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from cyberlab.db.models.events import Event
from cyberlab.events import bus
from cyberlab.events.store import append_event

_SEQUENCES = text("SELECT seq FROM events ORDER BY seq")


@pytest.fixture
async def role_sessions(migrated_database):
    async with AsyncExitStack() as stack:
        sessions = {}
        for name in ("api", "worker", "sandbox_manager", "reader"):
            role = "api" if name == "reader" else name
            engine = create_async_engine(migrated_database.role_urls[f"cyberlab_{role}"])
            stack.push_async_callback(engine.dispose)
            sessions[name] = await stack.enter_async_context(AsyncSession(engine))
        yield sessions


def _event(event_id):
    return Event(
        event_id=f"evt_{event_id}", event_type="system.config_updated",
        aggregate_type="system", aggregate_id="elo.k_factor", visibility="admin",
        payload_json=dict(config_key="elo.k_factor", effect_scope="immediate", updated_by="usr_fixture"),
    )


@pytest.mark.parametrize("first, second", [("api", "worker"), ("worker", "sandbox_manager"), ("sandbox_manager", "api")])
async def test_lock_precedes_sequence_allocation(role_sessions, first, second, record_property):
    holder, waiter, reader = (role_sessions[role] for role in (first, second, "reader"))
    await holder.begin()
    await waiter.begin()
    holder_pid = await holder.scalar(text("SELECT pg_backend_pid()"))
    waiter_pid = await waiter.scalar(text("SELECT pg_backend_pid()"))
    baseline = perf_counter()
    low = await append_event(holder, _event("low"))
    record_property("uncontended_append_ms", (perf_counter() - baseline) * 1000)

    async def append_and_commit():
        high = await append_event(waiter, _event("high"))
        await waiter.commit()
        return high

    start = perf_counter()
    async with asyncio.timeout(5), asyncio.TaskGroup() as group:
        pending = group.create_task(append_and_commit())
        blocking = text("SELECT :holder = ANY(pg_blocking_pids(:waiter))")
        while not await reader.scalar(blocking, {"holder": holder_pid, "waiter": waiter_pid}):
            await asyncio.sleep(0.01)
        assert not pending.done()
        assert await reader.scalar(text("SELECT last_value FROM events_seq_seq")) == low
        assert (await reader.scalars(_SEQUENCES)).all() == []
        await holder.commit()
        record_property(f"{first}_blocks_{second}_ms", (perf_counter() - start) * 1000)

    high = pending.result()
    record_property("contended_append_and_commit_ms", (perf_counter() - start) * 1000)
    assert high > low and (await reader.scalars(_SEQUENCES)).all() == [low, high]
    if second != "api":
        for sql in ("SELECT seq FROM events", "UPDATE events SET seq = 1 WHERE FALSE", "DELETE FROM events WHERE FALSE"):
            with pytest.raises(DBAPIError) as rejected:
                async with waiter.begin():
                    await waiter.execute(text(sql))
            assert rejected.value.orig.sqlstate == "42501"


@pytest.mark.parametrize("outcome", ["notified", "rollback", "unknown", "missed"])
async def test_business_and_event_commit_or_rollback_together(role_sessions, outcome, monkeypatch):
    writer, reader = role_sessions["api"], role_sessions["reader"]
    read = text("SELECT config_json FROM system_config WHERE config_key = 'elo.k_factor'")
    notifier = role_sessions["worker"]
    monkeypatch.setattr(bus, "SessionFactory", lambda: notifier)
    notify = AsyncMock(wraps=bus.notify_committed)
    monkeypatch.setattr(bus, "notify_committed", notify)

    async def lose_commit_confirmation(session):
        await AsyncSession.commit(session)
        raise ConnectionError("commit acknowledgement lost")

    if outcome == "missed":
        monkeypatch.setattr(notifier, "commit", lambda: lose_commit_confirmation(notifier))
    if outcome == "notified":
        payloads = asyncio.Queue()
        raw = await (await role_sessions["sandbox_manager"].connection()).get_raw_connection()
        listener = raw.driver_connection
        await listener.add_listener("cyberlab_events", lambda *args: payloads.put_nowait(args[-1]))
    commit = outcome != "rollback"
    async with writer.begin() as tx:
        await writer.execute(text("UPDATE system_config SET config_json = '40' WHERE config_key = 'elo.k_factor'"))
        seq = await append_event(writer, _event("atomic"))
        assert await reader.scalar(read) == 32
        assert (await reader.scalars(_SEQUENCES)).all() == []
        if outcome == "notified":
            await listener.execute("SELECT 1")
            assert payloads.empty()
        if not commit:
            await tx.rollback()
        elif outcome == "unknown":
            with pytest.raises(ConnectionError, match="commit acknowledgement lost"):
                await lose_commit_confirmation(writer)
                await bus.notify_committed(seq)
    if outcome in ("notified", "missed"):
        assert await bus.notify_committed(seq) == outcome
    if outcome == "notified":
        assert await asyncio.wait_for(payloads.get(), timeout=5) == str(seq)
    assert notify.call_count == int(outcome in ("notified", "missed"))
    assert await reader.scalar(read) == (40 if commit else 32)
    assert (await reader.scalars(_SEQUENCES)).all() == ([seq] if commit else [])
    assert await reader.scalar(text("SELECT last_value FROM events_seq_seq")) == seq
    if not commit:
        async with writer.begin():
            assert await append_event(writer, _event("after_gap")) == seq + 1


@pytest.mark.parametrize(("kind", "payload", "error"), [
    ("artifact.executed", {"artifact_id": "art_fixture"}, "Invalid event payload"),
    ("artifact.executed", {"artifact_id": "art_fixture", "duration_ms": None}, "Invalid event payload"),
    ("artifact.executed", {"artifact_id": "art_fixture", "duration_ms": "1"}, "Invalid event payload"),
    ("artifact.executed", {"artifact_id": "art_fixture", "duration_ms": True}, "Invalid event payload"),
    ("artifact.executed", {"artifact_id": "fla" "g{fixture}", "duration_ms": 1}, "Sensitive event payload"),
    ("policy.masked", {"policy_event_id": "pe_fixture", "stage": "post", "rule_category": "fixture"}, "visibility"),
], ids=["missing", "null", "string", "bool", "sensitive", "student-visibility"])
async def test_append_rejects_missing_transaction_and_invalid_event(role_sessions, kind, payload, error):
    writer = role_sessions["api"]
    event = _event("guard")
    with pytest.raises(ValueError, match="active transaction"):
        await append_event(writer, event)
    event.event_type, event.payload_json, event.visibility = kind, payload, "student"
    async with writer.begin():
        with pytest.raises(ValueError, match=error):
            await append_event(writer, event)
        assert await writer.scalar(text("SELECT is_called FROM events_seq_seq")) is False
        assert (await writer.scalars(_SEQUENCES)).all() == []


@pytest.mark.parametrize("nullable", [{}, {"exit_code": None}, {"exit_code": 0}], ids=["omitted", "null", "value"])
async def test_append_accepts_nullable_field(role_sessions, nullable):
    writer = role_sessions["api"]
    event = _event("nullable")
    event.event_type = "artifact.executed"
    event.visibility = None
    event.payload_json = {"artifact_id": "art_fixture", "duration_ms": 1, **nullable}
    async with writer.begin():
        seq = await append_event(writer, event)
    read = text("SELECT payload_json, visibility FROM events WHERE seq = :seq")
    assert (await writer.execute(read, {"seq": seq})).one() == (event.payload_json, "student")
