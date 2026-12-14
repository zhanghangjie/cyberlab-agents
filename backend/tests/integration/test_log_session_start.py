"""Registered HTTP session route with the real application lifespan and isolated API database."""
import hashlib

import httpx
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api

from cyberlab.api.v1 import events
from cyberlab.common.config import ConfigService
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.main_api import create_app

START = "/api/v1/sessions"
ASSIGN = "/api/v1/classes/a/assignments"
QUOTA = "/api/v1/admin/quotas"
KEY = " request-001 "


@pytest.fixture
async def log_api(classes_api, migrated_database, monkeypatch):
    _, engine, _ = classes_api
    async with engine.begin() as writer:
        await writer.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json)
            VALUES ('logs', 'demo_logs', 'Logs', 'log_analysis', 'published',
                    '{"public":{"dataset":{"dataset_id":"ds_demo"}}}')
        """))
    dsn = migrated_database.role_urls["cyberlab_api"]
    monkeypatch.setattr(events, "DATABASE_URL", dsn)
    app = create_app(lambda: ConfigService(dsn))
    assert "202" in app.openapi()["paths"][START]["post"]["responses"]
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            async def send(method, path, actor="s1", *, headers=(), **kwargs):
                if actor is None:
                    return await client.request(method, path, headers=headers, **kwargs)
                token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
                auth = ("Authorization", f"Bearer {token}")
                return await client.request(method, path, headers=[auth, *headers], **kwargs)

            keys = []
            for title in ("first", "second"):
                draft = await send("POST", ASSIGN, "t1", json={"scenario_id": "logs", "title": title})
                assert draft.status_code == 201
                key = draft.json()["assignment_id"]
                active = await send("PATCH", "/api/v1/assignments/" + key, "t1", json={"status": "active"})
                assert active.status_code == 200
                keys.append(key)
            visible = await send("GET", ASSIGN)
            assert visible.status_code == 200
            assert {row["assignment_id"] for row in visible.json()["items"]} == set(keys)
            yield send, engine, keys


async def set_limit(send, value):
    current = await send("GET", QUOTA, "a1")
    assert current.status_code == 200
    result = await send("PUT", QUOTA, "a1", headers=[("X-Config-Versions", current.headers["X-Config-Versions"])],
                        json=current.json() | {"max_active_sessions_per_student": value})
    assert result.status_code == 200


async def counts(engine):
    async with engine.connect() as reader:
        return (await reader.execute(text("""
            SELECT (SELECT count(*) FROM sessions), (SELECT count(*) FROM sim_runs),
                   (SELECT count(*) FROM events WHERE event_type='session.started'),
                   (SELECT count(*) FROM sandbox_sessions), (SELECT count(*) FROM agent_tasks)
        """))).one()


async def test_log_start_quota_replay_and_recovery(log_api, monkeypatch, caplog):
    send, engine, (first, second) = log_api
    await set_limit(send, 1)
    notices = []
    notify = bus.notify_committed

    async def after_commit(seq):
        notices.append(await counts(engine))
        return await notify(seq)

    monkeypatch.setattr(bus, "notify_committed", after_commit)
    body = {"assignment_id": first, "client_request_id": KEY}
    started = await send("POST", START, json=body, headers=[("Idempotency-Key", KEY)])
    assert started.status_code == 202 and notices == [(1, 1, 1, 0, 0)]
    response = started.json()
    session = response["session"]
    sid = session["session_id"]
    assert session["status"] == "active" and session["attempt_no"] == 1 and session["student_id"] == "s1"
    assert response["sandbox"] is response["task"] is None
    assert response["stream_url"] == f"/api/v1/events/stream?scope_type=session&scope_id={sid}"
    replay = await send("POST", START, json=body)
    assert replay.status_code == 202 and replay.json() == response and len(notices) == 1
    mismatch = await send("POST", START, json=body | {"assignment_id": second})
    assert mismatch.status_code == 409 and mismatch.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    assert first not in mismatch.text
    other = {"assignment_id": second, "client_request_id": KEY.strip()}
    full = await send("POST", START, json=other)
    assert full.status_code == 429 and full.headers["Retry-After"] == "1"
    assert full.json()["error"]["code"] == "QUOTA_EXCEEDED"
    assert full.json()["error"]["details"] == {"scope": "active_sessions"}
    assert await counts(engine) == (1, 1, 1, 0, 0) and len(notices) == 1
    digest = hashlib.sha256(KEY.encode()).hexdigest()
    async with engine.connect() as reader:
        row = (await reader.execute(text("""
            SELECT s.client_request_digest, s.status, r.status AS run_status, r.seed, r.state_json,
                   e.visibility, e.actor_id, e.payload_json FROM sessions s
            JOIN sim_runs r USING (session_id) JOIN events e USING (session_id)
            WHERE s.session_id=:sid AND e.event_type='session.started'
        """), {"sid": sid})).one()
        assert row.client_request_digest == digest and row.status == "active" and row.run_status == "running"
        assert row.seed and row.state_json == dict(dataset_id="ds_demo", randomization_seed=row.seed,
                                                   submission=None, submitted_at=None)
        assert row.visibility == "student" and row.actor_id == "s1"
        assert row.payload_json == dict(session_id=sid, assignment_id=first, scenario_id="logs",
                                        scenario_kind="log_analysis", attempt_no=1)
    for value in (KEY.strip(), digest, row.seed, "client_request_digest"):
        assert value not in started.text + replay.text + mismatch.text + full.text + caplog.text
    await set_limit(send, 2)
    assert (await send("POST", START, json=other)).status_code == 202
    assert await counts(engine) == (2, 2, 2, 0, 0)


async def test_log_validation_and_no_identifier_echo(log_api, caplog):
    send, engine, (first, _) = log_api
    body = {"assignment_id": first, "client_request_id": KEY}
    for values in ([""], [KEY.strip()], [KEY, KEY]):
        response = await send("POST", START, json=body, headers=[("Idempotency-Key", value) for value in values])
        assert response.status_code == 400 and KEY.strip() not in response.text
    for bad in ({"client_request_id": "a" * 7}, {"client_request_id": "b" * 65}, {KEY: "x"}):
        response = await send("POST", START, json=body | bad)
        assert response.status_code == 400 and KEY.strip() not in response.text + caplog.text
    for actor in ("t1", "a1", "s3"):
        assert (await send("POST", START, actor, json=body)).status_code == 403
    assert await counts(engine) == (0, 0, 0, 0, 0)


async def test_log_invalid_state_fails_closed(log_api):
    send, engine, (first, _) = log_api
    for attempts, spec in ((4, '{"public":{"dataset":{"dataset_id":"ds_demo"}}}'),
                           (3, '{"public":{"dataset":{"dataset_id":" "}}}'), (3, '{}')):
        async with engine.begin() as writer:
            await writer.execute(text("UPDATE assignments SET max_attempts=:n"), {"n": attempts})
            await writer.execute(text("UPDATE scenarios SET spec_json=CAST(:spec AS jsonb)"), {"spec": spec})
        response = await send("POST", START, json={"assignment_id": first, "client_request_id": KEY})
        assert response.status_code == 500 and response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert await counts(engine) == (0, 0, 0, 0, 0)


async def test_dataset_required_after_replay_before_both_limits(log_api):
    send, engine, (first, second) = log_api
    await set_limit(send, 1)
    body = {"assignment_id": first, "client_request_id": KEY}
    started = await send("POST", START, json=body)
    assert started.status_code == 202
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET max_attempts=1"))
        await writer.execute(text("""UPDATE scenarios SET spec_json='{"public":{"dataset":{"dataset_id":""}}}'"""))
    replay = await send("POST", START, json=body)
    assert replay.status_code == 202 and replay.json() == started.json()
    for assignment in (first, second):
        result = await send("POST", START, json={"assignment_id": assignment, "client_request_id": KEY.strip()})
        assert result.status_code == 500 and result.json()["error"]["code"] == "INTERNAL_ERROR"
    assert await counts(engine) == (1, 1, 1, 0, 0)
