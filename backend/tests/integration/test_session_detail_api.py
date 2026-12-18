"""§3.3.14 registered HTTP route, real bearer auth and isolated PostgreSQL roles."""
from hashlib import sha256

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import create_async_engine
from test_classes import classes_api as classes_api
from test_log_session_start import KEY, START, log_api as log_api
from test_session_list import create
from test_session_rollout import OLD, snapshot, web_api as web_api

from cyberlab.events import bus


async def read(log_api, sid, actor, expected=200, **kwargs):
    send, engine, _ = log_api
    before = await snapshot(engine)
    queries = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        queries.append(statement)

    event.listen(engine.sync_engine, "before_cursor_execute", capture)
    try:
        response = await send("GET", f"{START}/{sid}", actor, **kwargs)
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", capture)
    unchanged = before == await snapshot(engine)
    assert unchanged, "detail request changed persisted state"
    assert response.status_code == expected
    if actor is None:
        assert not queries
    else:
        assert len(queries) > 1
        assert queries[0] == "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"
        assert all(sql.strip().lower().startswith("select ") for sql in queries[1:])
    sql = " ".join(queries).lower()
    for field in ("agent_tasks", "sandbox_sessions", "terminal_tickets", "sim_runs", "scenarios",
                  "events", "evaluations", "reports", "flag_digest", "client_request_digest",
                  "score_summary", "for update", "pg_notify"):
        assert field not in sql
    for marker in ("private-", KEY.strip(), OLD, sha256(KEY.encode()).hexdigest(),
                   sha256(OLD.encode()).hexdigest(), "flag_digest", "client_request_digest"):
        assert marker not in response.text
    body = response.json()
    if expected != 200:
        return body["error"]
    assert "sessions.session_id" in sql
    assert set(body) == {"session", "sandbox"}
    assert body["sandbox"] is None and body["session"]["score_summary"] is None
    assert body["session"]["session_id"] == sid
    return body["session"]


async def test_log_history_permissions_and_revocation(log_api, monkeypatch):
    send, engine, (assignment, _) = log_api
    original = await create(send, assignment)
    sid = original["session_id"]
    notices = []
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    assert (await read(log_api, sid, None, 401))["code"] == "UNAUTHENTICATED"
    invalid = [("Authorization", "Bearer invalid")]
    assert (await read(log_api, sid, None, 401, headers=invalid))["code"] == "UNAUTHENTICATED"
    for actor in ("t2", "s2"):
        denied = await read(log_api, sid, actor, 403)
        unknown = await read(log_api, "unknown", actor, 403)
        assert denied["code"] == "FORBIDDEN"
        for key in ("code", "message", "details"):
            assert denied[key] == unknown[key]
    assert (await read(log_api, "unknown", "a1", 404))["code"] == "NOT_FOUND"
    for actor in ("s1", "t1", "a1"):
        assert await read(log_api, sid, actor) == original
    async with engine.begin() as db:
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        await db.execute(text("UPDATE classes SET status='archived', teacher_id='t2' WHERE class_id='a'"))
    assert await read(log_api, sid, "s1") == await read(log_api, sid, "t2") == original
    assert (await read(log_api, sid, "t1", 403))["code"] == "FORBIDDEN"
    async with engine.begin() as db:
        await db.execute(text("UPDATE users SET role='student' WHERE user_id='a1'"))
        await db.execute(text("UPDATE users SET must_change_password=true WHERE user_id='s1'"))
        await db.execute(text("UPDATE users SET status='disabled' WHERE user_id='t2'"))
    assert (await read(log_api, sid, "a1", 403))["code"] == "FORBIDDEN"
    assert (await read(log_api, sid, "s1", 403))["code"] == "PASSWORD_CHANGE_REQUIRED"
    assert (await read(log_api, sid, "t2", 403))["code"] == "USER_DISABLED"
    assert not notices


async def test_historical_web_projection_and_assignment_mismatches(web_api, log_api, migrated_database):
    _, engine = web_api
    async with engine.begin() as db:
        await db.execute(text("""
            UPDATE sessions SET score_summary='{"note":"private-score"}',
                flag_digest='{"item":"private-digest"}' WHERE session_id='original'
        """))
    manager = create_async_engine(migrated_database.role_urls["cyberlab_sandbox_manager"])
    try:
        async with manager.begin() as db:
            await db.execute(text("""
                INSERT INTO sandbox_sessions (sandbox_id, session_id, student_id, scenario_id, state,
                                              image_ref, network_name, endpoint_json)
                VALUES ('private-box','original','s1','web','ready','private-image','private-network',
                        '{"host":"private-endpoint"}')
            """))
    finally:
        await manager.dispose()
    original = await read(log_api, "original", "a1")
    assert original["scenario_id"] == "web" and original["assignment_id"] == "full"
    assert await read(log_api, "original", "s1") == await read(log_api, "original", "t1") == original
    for class_id, scenario_id in (("b", "web"), ("a", "logs")):
        async with engine.begin() as db:
            await db.execute(text("UPDATE assignments SET class_id=:c, scenario_id=:s WHERE assignment_id='full'"),
                             {"c": class_id, "s": scenario_id})
        for actor in ("s1", "t1", "t2"):
            assert (await read(log_api, "original", actor, 403))["code"] == "FORBIDDEN"
        assert await read(log_api, "original", "a1") == original
