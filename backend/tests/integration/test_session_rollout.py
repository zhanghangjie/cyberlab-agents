"""R-049: Web admission stays closed while authorized historical reads remain available."""
import hashlib

import httpx
import pytest
from sqlalchemy import event, text
from test_classes import classes_api as classes_api
from test_log_session_start import START, log_api as log_api, set_limit

from cyberlab.events import bus

OLD = "historical-request"
NEW = "new-web-request"


@pytest.fixture
async def web_api(log_api, monkeypatch):
    send, engine, _ = log_api
    await set_limit(send, 1)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE classes SET status='active' WHERE class_id='b'"))
        await writer.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json, image_ref)
            VALUES ('web', 'synthetic_web', 'Synthetic', 'web_attack', 'published', '{}', 'private-image')
        """))
        await writer.execute(text("""
            INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status, max_attempts)
            VALUES ('full','a','web','t1','active',1), ('other','a','web','t1','active',3),
                   ('closed','a','web','t1','closed',1), ('foreign','b','web','t2','active',1)
        """))
        await writer.execute(text("""
            INSERT INTO sessions (session_id, student_id, class_id, assignment_id, scenario_id,
                                  scenario_version, status, client_request_digest)
            VALUES ('original','s1','a','full','web',1,'active',:digest)
        """), {"digest": hashlib.sha256(OLD.encode()).hexdigest()})
        await writer.execute(text("""
            INSERT INTO agent_tasks (task_id, session_id, requester_id, agent_kind, task_kind, status,
                                     idempotency_key, input_json, timeout_seconds)
            VALUES ('private-task','original','s1','sandbox','sandbox_provision','succeeded','key','{}',10)
        """))
    notices = []
    monkeypatch.setattr(bus, "notify_committed", notices.append)

    async def no_external_transport(*args, **kwargs):
        pytest.fail("Unexpected outbound HTTP during phased admission")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", no_external_transport)

    async def start(assignment, key=NEW, actor="s1", headers=()):
        return await send("POST", START, actor, headers=headers,
                          json={"assignment_id": assignment, "client_request_id": key})

    yield start, engine
    assert not notices


async def snapshot(engine):
    async with engine.connect() as reader:
        return (await reader.execute(text("""
            SELECT (SELECT jsonb_agg(a ORDER BY assignment_id) FROM assignments a),
                   (SELECT jsonb_agg(s ORDER BY scenario_id) FROM scenarios s),
                   (SELECT jsonb_agg(s ORDER BY session_id) FROM sessions s),
                   (SELECT jsonb_agg(t ORDER BY task_id) FROM agent_tasks t),
                   (SELECT jsonb_agg(r ORDER BY sim_run_id) FROM sim_runs r),
                   (SELECT jsonb_agg(b ORDER BY sandbox_id) FROM sandbox_sessions b),
                   (SELECT jsonb_agg(e ORDER BY seq) FROM events e),
                   (SELECT last_value FROM events_seq_seq)
        """))).one()


async def test_web_unavailable_before_attempt_and_active_limits(web_api):
    start, engine = web_api
    before = await snapshot(engine)
    for assignment, actor in (("full", "s1"), ("other", "s1"), ("other", "s2")):
        response = await start(assignment, actor=actor)
        assert response.status_code == 503 and "retry-after" not in response.headers
        request_id = response.headers["x-request-id"]
        assert request_id and response.json() == {"error": {
            "code": "SCENARIO_UNAVAILABLE", "message": "当前场景暂不可用", "details": {}, "request_id": request_id,
        }}
    assert await snapshot(engine) == before


async def test_web_authorization_validation_and_conflicts_precede_503(web_api):
    start, engine = web_api
    before = await snapshot(engine)
    assert (await start("full", actor=None)).status_code == 401
    for actor, target in (("s1", "missing"), ("s1", "foreign"), ("s3", "full"), ("t1", "full")):
        denied = await start(target, OLD, actor)
        assert denied.status_code == 403 and denied.json()["error"]["code"] == "FORBIDDEN"
    assert (await start("closed")).status_code == 422
    assert (await start("other", headers=[("Idempotency-Key", OLD)])).status_code == 400
    conflict = await start("other", OLD)
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert OLD not in conflict.text and "full" not in conflict.text
    assert await snapshot(engine) == before
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE sessions SET class_id='b' WHERE session_id='original'"))
    mismatch = await start("full", OLD)
    assert mismatch.status_code == 422 and mismatch.json()["error"]["code"] == "ASSIGNMENT_MISMATCH"


async def test_web_replay_only_projects_current_session(web_api):
    start, engine = web_api
    before = await snapshot(engine)
    queries = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement.lower())

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        response = await start("full", OLD)
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
    assert queries and all("agent_tasks" not in sql and "sandbox_sessions" not in sql for sql in queries)
    assert response.status_code == 202
    data = response.json()
    assert data["sandbox"] is data["task"] is None
    assert data["session"]["session_id"] == "original" and data["session"]["status"] == "active"
    assert data["stream_url"] == "/api/v1/events/stream?scope_type=session&scope_id=original"
    for marker in (OLD, hashlib.sha256(OLD.encode()).hexdigest(), "private-image", "private-task"):
        assert marker not in response.text
    assert await snapshot(engine) == before
