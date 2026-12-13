"""Event stream against migrated PostgreSQL with real API credentials."""
import pytest
from fastapi import Request
from sqlalchemy import text
from test_classes import classes_api as classes_api  # noqa: PLC0414 - re-export pytest fixture

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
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
