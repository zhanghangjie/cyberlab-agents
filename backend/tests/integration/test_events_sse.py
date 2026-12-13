"""Event stream against migrated PostgreSQL with real API credentials."""
import asyncio
import json

import pytest
from fastapi import Request
from sqlalchemy import text
from test_classes import classes_api as classes_api  # noqa: PLC0414 - re-export pytest fixture

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1 import events
from cyberlab.common.config import ConfigService
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.main_api import create_app
from cyberlab.realtime.sse import Subscription, last_id


def subscribe(user="t1", scope="class", target="a", ids=(b"0",)):
    token = create_access_token(user, "admin", 300, DUMMY_PASSWORD_HASH)
    headers = [(b"authorization", f"Bearer {token}".encode()), *((b"last-event-id", i) for i in ids)]
    return Subscription(Request({"type": "http", "headers": headers}), scope, target)


@pytest.fixture
async def lab(classes_api):
    _, engine, request = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("INSERT INTO scenarios (scenario_id,code,name,kind,spec_json) "
                                "VALUES ('sc','log_analysis_demo','Demo','log_analysis','{}')"))
        await conn.execute(text("INSERT INTO assignments (assignment_id,class_id,scenario_id,assigned_by,status) "
                                "VALUES ('aa','a','sc','t1','active'),('ab','b','sc','t2','active')"))
        await conn.execute(text("INSERT INTO sessions (session_id,student_id,class_id,assignment_id,"
                                "scenario_id,scenario_version,status) VALUES "
                                "('sa','s3','a','aa','sc',1,'active'),('sb','s2','b','ab','sc',1,'active')"))
    return engine, request


_INSERT = text("INSERT INTO events (event_id,event_type,aggregate_type,aggregate_id,session_id,visibility,payload_json) "
               "VALUES (:id,'session.started','session','sa',:sid,:vis,'{}') RETURNING seq")


async def emit(conn, key, sid="sa", vis="student"):
    return await conn.scalar(_INSERT, {"id": key, "sid": sid, "vis": vis})


async def test_sse_replays_visible_events_after_cursor(lab):
    engine, _ = lab
    async with engine.connect() as conn:
        first = await emit(conn, "first")
        await conn.commit()
        await emit(conn, "gap")
        await conn.rollback()
        await emit(conn, "other", "sb")
        await emit(conn, "system", None)
        for level in ("student", "teacher", "admin"):
            await emit(conn, level, vis=level)
        await conn.commit()
    for who, scope, target, count in [("s3", "session", "sa", 1), ("t1", "class", "a", 2), ("a1", "class", "a", 3)]:
        stream = subscribe(who, scope, target, (f"00{first}".encode(),))
        await stream.read()
        assert [e.event_id for e in await stream.read()] == ["student", "teacher", "admin"][:count]


async def test_sse_rejects_cross_class_scope(lab):
    for who, scope, target in [("s1", "session", "sa"), ("s3", "class", "a"),
                               ("t1", "class", "b"), ("t1", "session", "sb"), ("a1", "class", "none")]:
        with pytest.raises(PlatformError) as error:
            await subscribe(who, scope, target).read()
        assert error.value.status_code == 403


def test_sse_validates_last_event_id():
    for ids in [(b"",), (b"1", b"2"), (b"\xff",), (b"+1",), (b"0" * 20,), (b"9223372036854775808",)]:
        with pytest.raises(PlatformError) as error:
            last_id(subscribe(ids=ids).request)
        assert (error.value.status_code, error.value.code) == (400, "INVALID_LAST_EVENT_ID")
    assert last_id(subscribe(ids=(b"9223372036854775807",)).request) == 2**63 - 1


async def test_sse_revalidates_each_batch(lab, monkeypatch):
    engine, _ = lab
    stream = subscribe(ids=())
    await stream.read()
    assert stream.cursor == 0
    async with engine.begin() as conn:
        first = await emit(conn, "before")
    original = deps.get_current_user

    async def revoke_after_auth(*args):
        user = await original(*args)
        async with engine.begin() as conn:
            await conn.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
            await emit(conn, "after")
        return user

    with monkeypatch.context() as patch:
        patch.setattr(deps, "get_current_user", revoke_after_auth)
        assert [e.seq for e in await stream.read()] == [first]
    with pytest.raises(PlatformError):
        await stream.read()


async def test_sse_initial_watermark_and_polling(lab, monkeypatch, migrated_database):
    engine, request = lab
    monkeypatch.setattr(events, "DATABASE_URL", migrated_database.role_urls["cyberlab_api"])
    app = create_app(lambda: ConfigService(events.DATABASE_URL))
    path = "/api/v1/events/stream"
    query = b"scope_type=class&scope_id=a"
    incoming, sent = asyncio.Queue(), asyncio.Queue()

    async def open_stream(ids, send=sent.put):
        task = asyncio.create_task(app({"type": "http", "method": "GET", "path": path, "query_string": query,
                                        "headers": subscribe(ids=ids).request.scope["headers"]}, incoming.get, send))
        start = await asyncio.wait_for(sent.get(), 3)
        assert start["status"] == 200 and dict(start["headers"])[b"content-type"].startswith(b"text/event-stream")
        return task

    async def frame(seq):
        body = (await asyncio.wait_for(sent.get(), 3))["body"].decode()
        assert body.startswith(f"id: {seq}\nevent: session.started\ndata: ") and body.endswith("retry: 3000\n\n")
        assert json.loads(body.splitlines()[2][6:])["seq"] == seq

    async with app.router.lifespan_context(app), engine.connect() as writer:
        probe = asyncio.Event()
        app.state.subscribers.add(probe)
        async with asyncio.timeout(5):
            while not probe.is_set():
                await writer.execute(text("NOTIFY cyberlab_events, '0'"))
                await writer.commit()
                await asyncio.sleep(0.05)
        app.state.subscribers.remove(probe)
        await emit(writer, "old")
        await writer.commit()
        first = await emit(writer, "new")
        task = await open_stream(())
        await writer.commit()  # no notification
        await frame(first)
        await incoming.put({"type": "http.disconnect"})
        await asyncio.wait_for(task, 3)
        assert not app.state.subscribers
        async def slow_send(message):
            if message.get("more_body"):
                await asyncio.Future()
            await sent.put(message)

        with monkeypatch.context() as patch:
            patch.setattr(events.EventStream, "lifetime", 0.5)
            await asyncio.wait_for(await open_stream((b"0",), slow_send), 2)
            assert not (await sent.get())["body"] and not app.state.subscribers
        second = await emit(writer, "offline")
        await writer.commit()
        task = await open_stream((str(first).encode(),))
        await frame(second)
        third = await emit(writer, "live")
        await writer.execute(text("NOTIFY cyberlab_events, '1'"))
        await writer.commit()
        await frame(third)
        await writer.execute(text("UPDATE users SET status='disabled' WHERE user_id='t1'"))
        await emit(writer, "revoked")
        await writer.commit()
        await asyncio.wait_for(task, 3)
        assert not (await sent.get())["body"] and not app.state.subscribers
        assert (await request("GET", "t1")).status_code == 403


@pytest.mark.parametrize("role,password", [("admin", None), ("teacher", "rotated")])
async def test_sse_revoked_credentials_or_role(lab, role, password):
    engine, _ = lab
    stream = subscribe()
    await stream.read()
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role=:r,password_hash=coalesce(:p,password_hash) "
                                "WHERE user_id='t1'"), {"r": role, "p": password})
        await emit(conn, "revoked")
    assert await anext(stream.batches(asyncio.Event()), None) is None


async def test_sse_future_cursor_ping_and_timeout(lab):
    engine, _ = lab
    async with engine.begin() as conn:
        await emit(conn, "earlier")
    stream = subscribe(ids=(b"9223372036854775807",))
    await stream.read()
    ticks = iter([0, 0, 15, 15, 15, 1800])
    batches = stream.batches(asyncio.Event(), ticks.__next__)
    assert await anext(batches) == []
    assert await anext(batches, None) is None


async def test_parallel_replay_after_disconnect(lab, monkeypatch, migrated_database):
    engine, _ = lab
    monkeypatch.setattr(events, "DATABASE_URL", migrated_database.role_urls["cyberlab_api"])
    app = create_app(lambda: ConfigService(events.DATABASE_URL))
    path = "/api/v1/events/stream"
    clock = asyncio.get_running_loop().time

    async def read(user, scope, target, cursor, expected):
        incoming, sent = asyncio.Queue(), asyncio.Queue()
        headers = subscribe(user, scope, target, (str(cursor).encode(),)).request.scope["headers"]
        query = f"scope_type={scope}&scope_id={target}".encode()
        request = dict(type="http", method="GET", path=path, headers=headers, query_string=query)
        task = asyncio.create_task(app(request, incoming.get, sent.put))
        try:
            assert (await sent.get())["status"] == 200
            for seq in expected:
                assert (await sent.get())["body"].startswith(f"id: {seq}\n".encode())
        finally:
            await incoming.put({"type": "http.disconnect"})
            await task

    async with app.router.lifespan_context(app), asyncio.timeout(12):
        cursor = 0
        for index in range(3):
            async with engine.begin() as writer:
                await emit(writer, f"outside{index}", "sb")
                staff = await emit(writer, f"teacher{index}", vis="teacher")
                shared = await emit(writer, f"shared{index}")
            started = clock()
            await asyncio.gather(read("t1", "class", "a", cursor, [staff, shared]),
                                 read("s3", "session", "sa", cursor, [shared]))
            print(f"SSE cursor={cursor}->{shared} replay_ms={(clock()-started)*1000:.1f} checked_out={engine.pool.checkedout()}")
            assert not app.state.subscribers and engine.pool.checkedout() == 0
            cursor = shared
