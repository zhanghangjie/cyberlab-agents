"""US-011 publication through authenticated HTTP and independent PostgreSQL reads."""
import asyncio
import re

import pytest
from sqlalchemy import text
from test_admin_quotas import settings_api as settings_api
from test_classes import classes_api as classes_api

from cyberlab.api.v1 import assignments
from cyberlab.events import bus

CLASS = "/api/v1/classes/a/assignments"
ITEM = "/api/v1/assignments/"
BODY = {"scenario_id": "log"}
PAST = "2001-01-01T00:00:00Z"
FUTURE = "2099-01-01T00:00:00Z"


@pytest.fixture
async def publish(classes_api, settings_api):
    _, engine, _ = classes_api
    async with engine.begin() as writer:
        await writer.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json) VALUES
              ('log', 'logs', 'First', 'log_analysis', 'published', '{"public":{}}'),
              ('other', 'other', 'Second', 'log_analysis', 'draft', '{"public":{}}')
        """))

    async def write(data, key=None, actor="t1", expected=None, path=CLASS, headers=()):
        create = key is None
        response = await settings_api(path if create else ITEM + key, actor=actor, json=data, headers=headers,
                                      method="POST" if create else "PATCH")
        assert response.status_code == (expected or (201 if create else 200))
        assert "private-marker" not in response.text
        return response.json()

    return write, engine


async def state(engine):
    async with engine.connect() as reader:
        rows = (await reader.execute(text("SELECT * FROM assignments ORDER BY assignment_id"))).all()
        events = (await reader.execute(text("SELECT * FROM events ORDER BY seq"))).all()
        return rows, events


async def test_publish_close_and_reopen(publish, settings_api, monkeypatch):
    write, engine = publish
    seen = []

    async def notify(seq):
        rows, events = await state(engine)
        assert events[-1].seq == seq and events[-1].aggregate_id == rows[0].assignment_id
        seen.append(rows[0].status)

    monkeypatch.setattr(bus, "notify_committed", notify)

    async def student_items():
        response = await settings_api(CLASS, actor="s1")
        assert response.status_code == 200
        return response.json()["items"]

    draft = await write(BODY | {"title": " 日志 ", "due_at": "2099-01-01T01:00:00+01:00"})
    key = draft["assignment_id"]
    assert re.fullmatch(r"asg_[0-9A-HJKMNP-TV-Z]{26}", key)
    assert draft["assigned_by"] == "t1" and draft["status"] == "draft" and draft["title"] == " 日志 "
    assert draft["max_attempts"] == 3 and draft["due_at"] == FUTURE and draft["weight_config_id"] is None
    assert await student_items() == []
    active = await write({"status": "active"}, key)
    assert await student_items() == [active]
    assert await write({"due_at": FUTURE, "title": draft["title"]}, key) == active
    await write({"status": "closed", "due_at": PAST}, key, "a1")
    assert await student_items() == []
    error = await write({"status": "active"}, key, expected=422)
    assert error["error"]["code"] == "SCENARIO_NOT_ASSIGNED"
    reopened = await write({"status": "active", "due_at": FUTURE, "title": None}, key)
    assert reopened["title"] is None and await student_items() == [reopened]
    rows, events = await state(engine)
    assert len(rows) == 1 and rows[0].title is None
    assert seen == ["draft", "active", "closed", "active"]
    assert [e.actor_id for e in events] == ["t1", "t1", "a1", "t1"]
    fields = [["due_at", "max_attempts", "scenario_id", "status", "title"], ["status"],
              ["due_at", "status"], ["due_at", "status", "title"]]
    for i, (event, changed) in enumerate(zip(events, fields, strict=True)):
        assert (event.event_type, event.aggregate_type, event.aggregate_id) == ("assignment.mutation", "assignment", key)
        assert event.visibility == "admin" and event.session_id is None
        assert event.payload_json == {"operation": "patch" if i else "create", "changed_fields": changed}


async def test_fractional_window_uses_actual_instants(publish):
    write, engine = publish
    draft = await write(BODY | {"start_at": "2099-01-01T00.5+01:00", "due_at": "20990101T0030,5+0100"})
    key = draft["assignment_id"]
    assert draft["start_at"] == "2098-12-31T23:30:00Z"
    assert draft["due_at"] == "2098-12-31T23:30:30Z"
    before = await state(engine)
    assert await write({"start_at": "20981231T233000Z", "due_at": "2098-12-31T23:30.5Z"}, key) == draft
    assert await state(engine) == before
    for patch in ({"start_at": "20981231T2330.5Z"}, {"due_at": "2098-12-31T23:29.9Z"}):
        assert (await write(patch, key, expected=400))["error"]["code"] == "VALIDATION_ERROR"
        assert await state(engine) == before


async def test_denied_writes_leave_no_history(publish):
    write, engine = publish
    key = (await write(BODY))["assignment_id"]
    before = await state(engine)
    for actor in ("s1", "a1", "t2"):
        await write(BODY, actor=actor, expected=403)
    for actor in ("s1", "t2"):
        await write({"title": "x"}, key, actor, 403)
    await write({}, "unknown", "a1", 404)
    await write({}, "unknown", "t1", 403)
    await write(BODY, actor="t2", path="/api/v1/classes/b/assignments", expected=409)
    for scenario in ("other", "missing"):
        await write({"scenario_id": scenario}, expected=403)
    for headers in ([("Idempotency-Key", "")], [("Idempotency-Key", "private-marker"), ("idempotency-key", "a")]):
        await write(BODY, expected=400, headers=headers)
        await write({}, key, expected=400, headers=headers)
        await write({}, key, "s1", 403, headers=headers)
    for bad in ({"max_attempts": None}, {"max_attempts": True}, {"max_attempts": "1"}, {"max_attempts": 4},
                {"title": "x" * 129}, {"title": "x\0"}, {"start_at": 1}, {"due_at": "2026-01-01T00:00:00"},
                {"start_at": "2026-01-01T00:00:00+00:70"}, {"due_at": "2026-01-01T00:00:00-0260"},
                {"grading_deadline": "2026-01-01X00:00:00Z"}, {"due_at": "2026-01-01T00:00:00+24:00"},
                {"start_at": FUTURE, "due_at": FUTURE}):
        assert (await write(BODY | bad, expected=400))["error"]["code"] == "VALIDATION_ERROR"
        assert (await write(bad, key, expected=400))["error"]["code"] == "VALIDATION_ERROR"
    await write({"status": None}, key, expected=400)
    await write({"scenario_id": "other"}, key, expected=400)
    assert await state(engine) == before


async def test_merged_window_publication_and_legacy_limit(publish):
    write, engine = publish
    key = (await write(BODY | {"start_at": FUTURE, "max_attempts": 1}))["assignment_id"]
    await write({"due_at": PAST}, key, expected=400)
    assert (await write({"status": "active"}, key))["status"] == "active"
    await write({"status": "closed"}, key)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE scenarios SET status='retired' WHERE scenario_id='log'"))
    before = await state(engine)
    await write({"status": "active"}, key, expected=422)
    assert await state(engine) == before
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET max_attempts=4"))
    before = await state(engine)
    await write({"max_attempts": 2}, key, expected=409)
    assert await state(engine) == before


async def test_lock_wait_rechecks_teacher_role(publish):
    write, engine = publish
    key = (await write(BODY))["assignment_id"]
    before = await state(engine)
    async with asyncio.timeout(6), asyncio.TaskGroup() as group:
        async with engine.begin() as writer:
            await writer.execute(text("UPDATE users SET role='student' WHERE user_id='t1'"))
            pending = group.create_task(write({"status": "active"}, key, expected=403))
            # The reader may connect after this transaction takes its first statistics snapshot.
            # Live lock rows prove that the request is waiting on this writer's transaction.
            blocking = text("""
                SELECT EXISTS (SELECT 1 FROM pg_locks WHERE NOT granted AND locktype='transactionid'
                               AND pg_backend_pid()=ANY(pg_blocking_pids(pid)))
            """)
            while not await writer.scalar(blocking):
                assert not pending.done()
    assert await state(engine) == before


async def test_audit_failure_rolls_back_create_and_patch(publish, monkeypatch):
    write, engine = publish
    key = (await write(BODY))["assignment_id"]
    before = await state(engine)
    real_append = assignments.append_event
    notices = []

    async def fail(tx, event):
        await real_append(tx, event)
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(assignments, "append_event", fail)
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    for data, target in ((BODY, None), ({"title": "changed"}, key)):
        with pytest.raises(RuntimeError, match="audit unavailable"):
            await write(data, target)
        assert not notices and await state(engine) == before
