"""US-007 / US-010: student seals the latest evidence, worker releases capacity."""
import asyncio
import json

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_classes import classes_api as classes_api
from test_log_evaluation import A, HIDDEN, ITEMS, STAMP
from test_log_session_concurrency import wait_for_block
from test_log_session_start import START, log_api as log_api, set_limit

from cyberlab.api.v1 import sessions
from cyberlab.dispatcher import worker
from cyberlab.events import bus

END = {"reason": "student_end"}
EMPTY = dict(client_seq=1, suspicious_sources=[], timeline=[], remediation=[])
FULL = dict(client_seq=2, suspicious_sources=ITEMS["suspicious_sources"][:2],
            timeline=[dict(occurred_at=STAMP, source_ip=A, event_type=str(i), description="sample") for i in range(4)],
            remediation=[dict(action_code=str(i), target="x", description="sample") for i in range(4)])


@pytest.fixture
async def practice(log_api):
    send, engine, (first, second) = log_api
    await set_limit(send, 1)
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden}',CAST(:h AS jsonb)) "
                              "WHERE scenario_id='logs'"), {"h": json.dumps(HIDDEN)})
    started = await send("POST", START, json=dict(assignment_id=first, client_request_id="practice-1"))
    assert started.status_code == 202
    root = START + "/" + started.json()["session"]["session_id"]

    async def another():
        return (await send("POST", START, json=dict(assignment_id=second, client_request_id="practice-2"))).status_code

    return send, engine, root + "/end", root + "/log-analysis/submissions", another


async def consume(migrated_database, engine, monkeypatch):
    service = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    stop = asyncio.Event()

    async def observe(seq):
        async with engine.connect() as db:
            name = await db.scalar(text("SELECT event_type FROM events WHERE seq=:seq"), {"seq": seq})
            if name in ("task.succeeded", "task.failed"):
                stop.set()

    monkeypatch.setattr(bus, "notify_committed", observe)
    try:
        async with asyncio.timeout(15):
            await worker.run_worker(async_sessionmaker(service), stop)
    finally:
        await service.dispose()


@pytest.mark.parametrize("points", [None, 0, 100])
async def test_end_evaluate_and_reenter(practice, migrated_database, monkeypatch, points):
    send, engine, end, path, another = practice
    if points is not None:
        latest = await send("POST", path, json=EMPTY)
        if points:
            latest = await send("POST", path, json=FULL)
        assert latest.status_code == 201
        assert (await send("GET", path, "t1")).json() == latest.json()
    reason = "give_up" if points is None else "student_end"
    notices = []

    async def observe(seq):
        async with engine.connect() as db:
            notices.append((await db.execute(text("""
                SELECT event_type, visibility, t.status FROM events e JOIN agent_tasks t USING(session_id)
                WHERE e.seq=:seq
            """), {"seq": seq})).one())

    monkeypatch.setattr(bus, "notify_committed", observe)
    reply = await send("POST", end, json={"reason": reason}, headers=[("Idempotency-Key", "untrusted")])
    assert reply.status_code == 202
    session = reply.json()
    assert session["status"] == "completing" and session["end_reason"] == reason and session["ended_at"] is None
    assert notices == [("session.completing", "student", "queued"), ("task.queued", "admin", "queued")]
    assert (await send("POST", path, json=EMPTY)).status_code == 409
    async with engine.connect() as db:
        task = (await db.execute(text("SELECT * FROM agent_tasks"))).mappings().one()
        assert task["idempotency_key"] == "log-evaluation:" + session["session_id"]
        assert task["input_json"] == {"session_id": session["session_id"]} and task["requester_id"] == "s1"
        status, state, ended = (await db.execute(text("SELECT status,state_json,ended_at FROM sim_runs"))).one()
        assert ended and not await db.scalar(text("SELECT count(*) FROM evaluations"))
        if points is None:
            assert status == "running" and state["submission"] is state["submitted_at"] is None
        else:
            assert status == "submitted" and state["submission"]["submission_id"] == latest.json()["submission_id"]
    assert await another() == 429
    await consume(migrated_database, engine, monkeypatch)
    async with engine.connect() as db:
        grade = (await db.execute(text("""
            SELECT s.status,s.end_reason,s.ended_at IS NOT NULL,t.status,e.status,e.practical_score,e.weighted_total
            FROM sessions s JOIN agent_tasks t USING(session_id) JOIN evaluations e USING(session_id)
        """))).one()
        draft = "missing_evidence" if points is None else "auto_draft"
        assert grade == ("completed", reason, True, "succeeded", draft, points, None)
    assert (await send("POST", end, json=END)).status_code == 409
    assert await another() == 202


async def test_failed_evaluation_keeps_capacity(practice, migrated_database, monkeypatch):
    send, engine, end, _, another = practice
    assert (await send("POST", end, json=END)).status_code == 202
    async with engine.begin() as db:
        await db.execute(text("UPDATE sim_runs SET seed='damaged'"))
    await consume(migrated_database, engine, monkeypatch)
    async with engine.connect() as db:
        assert (await db.execute(text("""
            SELECT s.status,t.status,t.attempts FROM sessions s JOIN agent_tasks t USING(session_id)
        """))).one() == ("completing", "failed", 3)
        assert not await db.scalar(text("SELECT count(*) FROM evaluations"))
    assert await another() == 429


async def unchanged(engine):
    async with engine.connect() as db:
        assert (await db.execute(text("""
            SELECT s.status,s.end_reason,r.ended_at FROM sessions s JOIN sim_runs r USING(session_id)
        """))).one() == ("active", None, None)
        assert not await db.scalar(text("SELECT count(*) FROM agent_tasks"))
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type IN "
                                        "('session.completing','task.queued')"))


async def test_access_and_validation(practice, caplog):
    send, engine, end, _, _ = practice
    for actor, status in ((None, 401), ("s2", 403), ("t1", 403), ("a1", 403)):
        assert (await send("POST", end, actor, json=END)).status_code == status
    assert (await send("POST", START + "/unknown/end", json=END)).status_code == 403
    for invalid in ({}, {"reason": "admin_reap"}, END | {"practical_score": 100}):
        assert (await send("POST", end, json=invalid)).status_code == 400
    bad = await send("POST", end, json=END | {"private-end-key": "private-end-value"})
    assert bad.status_code == 400 and "private-end" not in bad.text + caplog.text
    await unchanged(engine)


@pytest.mark.parametrize("change,code", [
    ("UPDATE users SET status='disabled' WHERE user_id='s1'", 403),
    ("UPDATE users SET role='teacher' WHERE user_id='s1'", 403),
    ("UPDATE users SET password_hash='changed' WHERE user_id='s1'", 401),
    ("UPDATE sessions SET student_id='s2'", 403),
    ("UPDATE sessions SET class_id='b'", 403),
    ("UPDATE scenarios SET version=2 WHERE scenario_id='logs'", 503),
    ("UPDATE scenarios SET kind='web_attack', image_ref='demo' WHERE scenario_id='logs'", 422),
    ("UPDATE sim_runs SET state_json='{}'", 503),
])
async def test_waiting_end_rechecks_scope(practice, change, code):
    send, engine, end, _, _ = practice
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as db:
        holder = await db.scalar(text("SELECT pg_backend_pid()"))
        assert (await db.execute(text(change))).rowcount > 0
        pending = group.create_task(send("POST", end, json=END))
        await wait_for_block(db, holder, "transactionid", pending)
    assert pending.result().status_code == code
    await unchanged(engine)


async def test_holder_can_still_end(practice):
    send, engine, end, path, _ = practice
    async with engine.begin() as db:
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        await db.execute(text("UPDATE classes SET status='archived' WHERE class_id='a'"))
        await db.execute(text("UPDATE scenarios SET status='retired' WHERE scenario_id='logs'"))
    assert (await send("POST", path, json=EMPTY)).status_code == 403
    assert (await send("POST", end, json=END)).status_code == 202


@pytest.mark.parametrize("first,second", [("end", "end"), ("end", "submit"), ("submit", "end")])
async def test_end_serializes(practice, monkeypatch, first, second):
    send, engine, end, path, _ = practice
    pending = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    append = sessions.append_event

    async def pause(db, event):
        seq = await append(db, event)
        if not pending.done():
            pending.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
            await release.wait()
        return seq

    def action(op):
        return send("POST", end, json=END) if op == "end" else send("POST", path, json=FULL)

    monkeypatch.setattr(sessions, "append_event", pause)
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.connect() as db:
        a = group.create_task(action(first))
        holder = await pending
        b = group.create_task(action(second))
        await wait_for_block(db, holder, "transactionid", b)
        await unchanged(engine)
        release.set()
    assert (a.result().status_code, b.result().status_code) == ((202, 409) if first == "end" else (201, 202))
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT count(*) FROM agent_tasks")) == 1
        assert await db.scalar(text("SELECT count(*) FROM events WHERE event_type='task.queued'")) == 1
        assert await db.scalar(text("SELECT status FROM sim_runs")) == ("running" if first == "end" else "submitted")


async def test_queue_event_failure_rolls_back(practice, monkeypatch):
    send, engine, end, _, _ = practice
    append = sessions.append_event
    notices = []

    async def fail(db, event):
        seq = await append(db, event)
        if event.event_type == "task.queued":
            raise RuntimeError("private-error")
        return seq

    monkeypatch.setattr(sessions, "append_event", fail)
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    reply = await send("POST", end, json=END)
    assert reply.status_code == 500 and "private-error" not in reply.text and not notices
    await unchanged(engine)


async def test_task_key_collision_does_not_adopt_foreign_job(practice, caplog):
    send, engine, end, _, _ = practice
    async with engine.begin() as db:
        await db.execute(text("""
            INSERT INTO agent_tasks(task_id,requester_id,agent_kind,task_kind,status,
                                    idempotency_key,input_json,timeout_seconds)
            SELECT 'existing','s1','profile','profile_refresh','queued',
                   'log-evaluation:' || session_id,'{}',30 FROM sessions
        """))
    reply = await send("POST", end, json=END)
    assert reply.status_code == 500 and "log-evaluation:" not in reply.text + caplog.text
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT task_id,session_id,status FROM agent_tasks"))).one() == (
            "existing", None, "queued")
        assert (await db.execute(text("SELECT s.status,s.end_reason,r.ended_at FROM sessions s "
                                     "JOIN sim_runs r USING(session_id)"))).one() == ("active", None, None)
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type IN "
                                        "('session.completing','task.queued')"))
