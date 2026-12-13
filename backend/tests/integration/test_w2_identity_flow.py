"""W2 E01 identity, membership and stream revocation against migrated PostgreSQL."""
import asyncio
import secrets

from sqlalchemy import text
from test_admin_users import manage as manage
from test_classes import classes_api as classes_api
from test_events_sse import emit, lab as lab, subscribe

from cyberlab.api.v1 import events
from cyberlab.common.config import ConfigService
from cyberlab.main_api import create_app

CLASSES = "/api/v1/classes"
STREAM = "/api/v1/events/stream"


async def first_login(client, username, initial):
    async def login(password):
        response = await client.post("/api/v1/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200
        return {"Authorization": "Bearer " + response.json()["access_token"]}

    restricted = await login(initial)
    blocked = await client.get(CLASSES, headers=restricted)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    replacement = secrets.token_urlsafe(24)
    changed = await client.post("/api/v1/auth/change-password", headers=restricted,
                                json={"current_password": initial, "new_password": replacement})
    assert changed.status_code == 200
    assert (await client.get(CLASSES, headers=restricted)).status_code == 401
    return await login(replacement)


async def test_teacher_to_csv_student(manage, classes_api):
    client = manage.client
    created = await manage(json={"username": "17001", "display_name": "Teacher", "role": "teacher"})
    assert created.status_code == 201
    teacher_id = created.json()["user"]["user_id"]
    teacher = await first_login(client, "17001", created.json()["initial_password"])
    group = await client.post(CLASSES, headers=teacher, json={"name": "E01"})
    assert group.status_code == 201
    class_id = group.json()["class_id"]
    csv = b"student_no,display_name,username,email\n017002,Student,,"
    result = await client.post(f"{CLASSES}/{class_id}/members/import", headers=teacher,
                               files={"file": ("members.csv", csv)})
    assert result.status_code == 200 and result.json()["rows"][0]["status"] == "created"
    student = await first_login(client, "017002", result.json()["rows"][0]["initial_password"])
    detail = await client.get(f"{CLASSES}/{class_id}", headers=student)
    assert detail.status_code == 200 and detail.json()["teacher_id"] == teacher_id
    async with classes_api[1].connect() as conn:
        state = await conn.execute(text("SELECT m.status,u.must_change_password FROM users u JOIN class_members m "
                                        "ON u.user_id=m.student_id WHERE u.student_no='017002' AND m.class_id=:id"),
                                   {"id": class_id})
        assert state.one() == ("active", False)
        audit = (await conn.execute(text("SELECT actor_id,aggregate_id,payload_json FROM events "
                                         "WHERE event_type='user.admin_mutation'"))).one()
        assert (audit.actor_id, audit.aggregate_id, audit.payload_json["operation"]) == ("a1", teacher_id, "create")


async def test_leave_preserves_own_session(classes_api, lab, manage):
    get, engine, request = classes_api
    added = await request("POST", "t1", "a/members", json={"student_ids": ["s3"]})
    assert added.status_code == 200 and (await get("s3", "a"))["class_id"] == "a"
    assert "s3" in {member["student_id"] for member in (await get("t1", "a/members"))["items"]}
    assert (await request("DELETE", "t1", "a/members/s3")).status_code == 204
    assert (await get("s3"))["items"] == []
    for path in ("a", "b"):
        assert (await get("s3", path, expected=403))["error"]["code"] == "FORBIDDEN"
    async with engine.begin() as conn:
        assert await conn.scalar(text("SELECT status FROM class_members WHERE student_id='s3' AND class_id='a'")) == "removed"
        await emit(conn, "own")
        await emit(conn, "outside", "sb")
    stream = subscribe("s3", "session", "sa")
    await stream.read()
    assert [event.event_id for event in await stream.read()] == ["own"]
    async with asyncio.timeout(5):
        denied = await manage.client.get(STREAM, params={"scope_type": "session", "scope_id": "sb"},
                                         headers=stream.request.headers)
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "FORBIDDEN"


async def test_disable_closes_stream_and_refuses_reconnect(lab, manage, migrated_database, monkeypatch):
    engine, _ = lab
    monkeypatch.setattr(events, "DATABASE_URL", migrated_database.role_urls["cyberlab_api"])
    app = create_app(lambda: ConfigService(events.DATABASE_URL))
    incoming, sent = asyncio.Queue(), asyncio.Queue()
    headers = subscribe().request.scope["headers"]
    scope = {"type": "http", "method": "GET", "path": STREAM,
             "query_string": b"scope_type=class&scope_id=a", "headers": headers}
    async with engine.begin() as conn:
        seq = await emit(conn, "before")
    async with app.router.lifespan_context(app), asyncio.timeout(8):
        task = asyncio.create_task(app(scope, incoming.get, sent.put))
        try:
            assert (await sent.get())["status"] == 200
            assert (await sent.get())["body"].startswith(f"id: {seq}\n".encode())
            disabled = await manage(method="PATCH", path="/t1", json={"status": "disabled"})
            assert disabled.status_code == 200
            async with engine.begin() as conn:
                assert await conn.scalar(text("SELECT status FROM users WHERE user_id='t1'")) == "disabled"
                audit = await conn.scalar(text("SELECT payload_json FROM events WHERE event_type='user.admin_mutation' "
                                               "AND actor_id='a1' AND aggregate_id='t1'"))
                assert audit == {"operation": "patch", "changed_fields": ["status"]}
                await emit(conn, "after")
            await task
            assert not (await sent.get())["body"] and sent.empty() and not app.state.subscribers
        finally:
            await incoming.put({"type": "http.disconnect"})
            await task
        scope["headers"] = [headers[0], (b"last-event-id", str(seq).encode())]
        await app(scope, asyncio.Queue().get, sent.put)
        assert (await sent.get())["status"] == 403
        assert b"USER_DISABLED" in (await sent.get())["body"]
