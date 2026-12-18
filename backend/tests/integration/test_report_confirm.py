"""R-058: only the owner may freeze a verified, committed evidence report."""
import asyncio

import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_end import practice as practice
from test_log_session_concurrency import wait_for_block
from test_log_session_start import log_api as log_api
from test_report_generate import PROBE, rejected, report_ready as report_ready

from cyberlab.api.v1 import reports
from cyberlab.db.models.events import Event
from cyberlab.dispatcher import worker


@pytest.fixture
async def draft(report_ready):
    send, engine, path, grade, factory, events = report_ready
    read = path[:-1]
    queued = await send("POST", path, "t1", json={})
    assert queued.status_code == 202
    rejected(await send("GET", read), 404, "NOT_FOUND")
    assert await worker.run_once(factory)
    rid = queued.json()["report_id"]
    reply = await send("GET", read)
    assert reply.status_code == 200
    card = reply.json()
    assert card["report_id"] == rid and card["version"] == 1 and card["report_status"] == "draft"
    assert card["missing_evidence"] == grade["evidence_refs"]["missing_items"]
    assert card["degraded"] is True and len(card["sections"]) == 3
    assert "task" not in card and "sections_json" not in card
    events.clear()
    return send, engine, read, f"/api/v1/reports/{rid}/confirm", card, grade, events


@pytest.mark.parametrize("report_ready", [False, True], indirect=True)
async def test_owner_freezes_once(draft):
    send, engine, read, confirm, card, grade, events = draft
    rid = card["report_id"]
    key = [("Idempotency-Key", "report-confirm:" + rid)]
    async with engine.connect() as db:
        before = (await db.execute(text("SELECT * FROM reports"))).mappings().one()
        tasks = (await db.execute(text("SELECT * FROM agent_tasks ORDER BY task_id"))).all()
    replies = await asyncio.gather(*(send("POST", confirm, headers=key) for _ in range(2)))
    success, conflict = sorted(replies, key=lambda r: r.status_code)
    assert success.status_code == 200 and success.json() == card | {"report_status": "student_confirmed"}
    rejected(conflict, 409, "REPORT_LOCKED")
    rejected(await send("POST", confirm), 409, "REPORT_LOCKED")
    rejected(await send("POST", read + "s", json={}), 409, "REPORT_LOCKED")
    assert (await send("GET", read, "t1")).json() == success.json()
    assert events == ["report.student_confirmed"]
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM reports"))).mappings().one() == dict(before, status="student_confirmed")
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        assert (await db.execute(text("SELECT * FROM agent_tasks ORDER BY task_id"))).all() == tasks
        assert (await db.execute(text("""
            SELECT actor_id,visibility,session_id,aggregate_type,aggregate_id,payload_json FROM events
            WHERE event_type='report.student_confirmed'
        """))).one() == ("s1", "teacher", grade["session_id"], "report", rid, dict(report_id=rid, version=1))


@pytest.mark.parametrize("match", ["both", "aggregate", "payload", "neither"])
async def test_draft_with_existing_confirmation_evidence(draft, match):
    send, engine, _, confirm, card, grade, notices = draft
    rid = card["report_id"]
    other = "rpt_" + "6" * 26
    aggregate = rid if match in ("both", "aggregate") else other
    payload = rid if match in ("both", "payload") else other
    async with engine.begin() as db:
        await db.execute(Event.__table__.insert().values(
            event_id="evt_" + "6" * 26, event_type="report.student_confirmed", aggregate_type="report",
            aggregate_id=aggregate, session_id=grade["session_id"], actor_id=card["student_id"],
            visibility="teacher", payload_json={"report_id": payload, "version": 1},
        ))
        before = (await db.execute(text("SELECT * FROM reports"))).mappings().one()

    reply = await send("POST", confirm, headers=[("Idempotency-Key", "report-confirm:" + rid)])
    if match == "neither":
        assert reply.status_code == 200 and reply.json() == card | {"report_status": "student_confirmed"}
        assert notices == ["report.student_confirmed"]
    else:
        rejected(reply, 500, "INTERNAL_ERROR")
        assert not notices

    async with engine.connect() as db:
        after = (await db.execute(text("SELECT * FROM reports"))).mappings().one()
        assert after == (dict(before, status="student_confirmed") if match == "neither" else before)
        rows = (await db.execute(text("""
            SELECT aggregate_id, payload_json FROM events
            WHERE event_type='report.student_confirmed' ORDER BY seq
        """))).all()
        expected = [(aggregate, {"report_id": payload, "version": 1})]
        if match == "neither":
            expected.append((rid, {"report_id": rid, "version": 1}))
        assert rows == expected


async def test_history_and_waiting_revocation(draft):
    send, engine, read, confirm, card, _, events = draft
    for actor in ("t1", "t2", "s2", "a1"):
        rejected(await send("POST", confirm, actor, content=PROBE), 403, "FORBIDDEN")
    for actor in ("s2", "t2"):
        rejected(await send("GET", read, actor), 403, "FORBIDDEN")
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as db:
        holder = await db.scalar(text("SELECT pg_backend_pid()"))
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        pending = group.create_task(send("POST", confirm))
        await wait_for_block(db, holder, "transactionid", pending)
    rejected(pending.result(), 403, "FORBIDDEN")
    assert (await send("GET", read)).json() == card
    async with engine.begin() as db:
        await db.execute(text("UPDATE class_members SET status='active' WHERE student_id='s1'"))
        await db.execute(text("UPDATE classes SET status='archived',teacher_id='t2' WHERE class_id='a'"))
    rejected(await send("GET", read, "t1"), 403, "FORBIDDEN")
    rejected(await send("POST", confirm), 409, "CONFLICT")
    for actor in ("s1", "a1", "t2"):
        assert (await send("GET", read, actor)).json() == card
    assert not events


async def test_body_secrecy_and_rollback(draft, monkeypatch, caplog):
    send, engine, read, confirm, card, _, events = draft
    for body in (" ", "null", "{}", PROBE):
        rejected(await send("POST", confirm, content=body), 400, "VALIDATION_ERROR")
    for keys in ([""], [PROBE], ["report-confirm:" + card["report_id"]] * 2):
        rejected(await send("POST", confirm, headers=[("Idempotency-Key", v) for v in keys]), 400, "VALIDATION_ERROR")

    async def fail(db, event):
        raise RuntimeError(PROBE)

    monkeypatch.setattr(reports, "append_event", fail)
    rejected(await send("POST", confirm), 500, "INTERNAL_ERROR")
    assert (await send("GET", read)).json() == card and not events
    async with engine.connect() as db:
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type='report.student_confirmed'"))
    assert PROBE not in caplog.text


@pytest.mark.parametrize("damage,status", [
    ("reports SET student_id='s2'", 403),
    ("reports SET markdown_text='private-probe'", 500),
    ("""reports SET sections_json=sections_json || '{"degraded":1}'""", 500),
    ("reports SET student_notes='private-probe'", 500),
    ("evaluations SET comment_text=NULL", 500),
    ("agent_tasks SET output_json='{}' WHERE agent_kind='reporter'", 500),
    ("""agent_tasks SET input_json=input_json || '{"report_version":true}' WHERE agent_kind='reporter'""", 500),
])
async def test_reject_wrong_owner_and_corrupt_evidence(draft, damage, status):
    send, engine, read, confirm, _, _, events = draft
    async with engine.begin() as db:
        assert (await db.exec_driver_sql("UPDATE " + damage)).rowcount == 1
    for actor in ("s1", "t1"):
        rejected(await send("GET", read, actor), status, "FORBIDDEN" if status == 403 else "INTERNAL_ERROR")
    rejected(await send("GET", read, "a1"), 500, "INTERNAL_ERROR")
    rejected(await send("GET", read, "s2"), 403, "FORBIDDEN")
    rejected(await send("POST", confirm), status, "FORBIDDEN" if status == 403 else "INTERNAL_ERROR")
    assert not events


async def test_missing_notice_cannot_reconfirm(draft, monkeypatch):
    send, engine, read, confirm, card, _, _ = draft
    observed = []

    async def drop(seq):
        async with engine.connect() as db:
            observed.append(await db.scalar(text("SELECT status FROM reports")))

    monkeypatch.setattr(reports.bus, "notify_committed", drop)
    async with engine.begin() as db:
        await db.execute(text("UPDATE assignments SET status='closed'"))
        await db.execute(text("UPDATE scenarios SET status='retired'"))
    assert (await send("POST", confirm)).status_code == 200
    assert observed == ["student_confirmed"]
    rejected(await send("POST", confirm), 409, "REPORT_LOCKED")
    assert (await send("GET", read)).json() == card | {"report_status": "student_confirmed"}


@pytest.mark.parametrize("actor,expected,code", [
    ("s1", 400, "VALIDATION_ERROR"), ("s2", 403, "FORBIDDEN"),
])
async def test_slow_body_holds_no_business_locks(draft, actor, expected, code):
    send, engine, read, confirm, card, _, events = draft
    waiting = asyncio.Event()
    release = asyncio.Event()
    consumed_tail = False

    async def slow_input():
        nonlocal consumed_tail
        waiting.set()
        await release.wait()
        yield b"x"
        consumed_tail = True
        yield PROBE.encode()

    async with asyncio.timeout(8), asyncio.TaskGroup() as group:
        pending = group.create_task(send("POST", confirm, actor, content=slow_input()))
        await waiting.wait()
        async with engine.begin() as db:
            for table in ("sessions", "classes", "users", "class_members", "assignments",
                          "scenarios", "evaluations", "reports"):
                rows = await db.execute(text(f"SELECT 1 FROM {table} FOR UPDATE NOWAIT"))
                assert rows.first() is not None
        assert not pending.done()
        release.set()
    rejected(pending.result(), expected, code)
    assert not consumed_tail and not events
    assert (await send("GET", read)).json() == card
