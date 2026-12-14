"""R-057: explicit request through real API, dispatcher and worker."""
import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_classes import classes_api as classes_api
from test_evaluation_read import finish
from test_log_end import practice as practice
from test_log_session_concurrency import wait_for_block
from test_log_session_start import START, log_api as log_api

from cyberlab.api.v1 import reports
from cyberlab.dispatcher import worker

PROBE = "private-probe"


@pytest.fixture
async def report_ready(practice, migrated_database, monkeypatch, request):
    send, engine, _, grade = await finish(practice, migrated_database, monkeypatch, getattr(request, "param", True))
    path = f"{START}/{grade['session_id']}/reports"
    service = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    events = []

    async def observe(seq):
        async with engine.connect() as db:
            events.append(await db.scalar(text("SELECT event_type FROM events WHERE seq=:seq"), dict(seq=seq)))

    monkeypatch.setattr(reports.bus, "notify_committed", observe)
    try:
        yield send, engine, path, grade, async_sessionmaker(service), events
    finally:
        await service.dispose()


def rejected(reply, status, code):
    assert reply.status_code == status and PROBE not in reply.text
    error = reply.json()["error"]
    assert error["code"] == code and error["details"] == {}
    assert error["request_id"] == reply.headers["X-Request-ID"]
    if status == 500:
        assert error["message"] == "Internal server error"


@pytest.mark.parametrize("report_ready", [False, True], indirect=True)
async def test_concurrent_generate_then_dispatch(report_ready, monkeypatch):
    send, engine, path, grade, factory, events = report_ready
    paused = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    append = reports.append_event

    async def pause(db, event):
        seq = await append(db, event)
        paused.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
        await release.wait()
        return seq

    key = "log-report:" + grade["session_id"]
    first, second = ("t1", "s1") if grade["practical_score"] is None else ("s1", "t1")
    with monkeypatch.context() as patch:
        patch.setattr(reports, "append_event", pause)
        async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.connect() as db:
            initial = group.create_task(send("POST", path, first, json={}))
            holder = await paused
            replay = group.create_task(send("POST", path, second, json={"student_notes": None},
                                            headers=[("Idempotency-Key", key)]))
            await wait_for_block(db, holder, "transactionid", replay)
            assert not events and not await worker.run_once(factory)
            release.set()
    assert initial.result().status_code == replay.result().status_code == 202
    queued = initial.result().json()
    assert queued == replay.result().json() and events == ["task.queued"]
    tid = queued["task"]["task_id"]
    rid = "rpt_" + tid[4:]
    assert queued == dict(report_id=rid, task=dict(task_id=tid, status="queued", attempts=0,
        result=None, error_code=None, started_at=None, finished_at=None))
    async with engine.connect() as db:
        row = (await db.execute(text("SELECT * FROM agent_tasks WHERE agent_kind='reporter'"))).one()
        assert row.requester_id == first and row.idempotency_key == key
        assert row.input_json == dict(session_id=grade["session_id"], evaluation_id=grade["evaluation_id"],
                                      report_id=rid, report_version=1)
        assert not await db.scalar(text("SELECT count(*) FROM reports"))
    assert await worker.run_once(factory)
    done = await send("POST", path, second, json={})
    assert done.status_code == 202 and done.json()["report_id"] == rid
    task = done.json()["task"]
    assert task["status"] == "succeeded" and task["result"] == {"report_id": rid}
    assert task["started_at"] and task["finished_at"] and task["attempts"] == 1
    assert events == ["task.queued", "task.running", "report.draft", "task.succeeded"]
    async with engine.begin() as db:
        assert await db.scalar(text("SELECT report_id FROM reports WHERE status='draft'")) == rid
        await db.execute(text("UPDATE reports SET student_id='s2'"))
    rejected(await send("POST", path, json={}), 500, "INTERNAL_ERROR")


async def test_rejections_and_rollback(report_ready, monkeypatch, caplog):
    send, engine, path, grade, _, events = report_ready
    for actor in ("s2", "t2", "a1"):
        rejected(await send("POST", path, actor, json={"student_notes": PROBE}), 403, "FORBIDDEN")
    rejected(await send("POST", START + "/unknown/reports", json={}), 403, "FORBIDDEN")
    rejected(await send("POST", path, None, json={}), 401, "UNAUTHENTICATED")
    for body in (None, [], {PROBE: "x"}, {"student_notes": ""}, {"student_notes": PROBE}):
        rejected(await send("POST", path, json=body), 400, "VALIDATION_ERROR")
    key = "log-report:" + grade["session_id"]
    for values in ([""], [PROBE], [key, key]):
        rejected(await send("POST", path, json={}, headers=[("Idempotency-Key", v) for v in values]),
                 400, "VALIDATION_ERROR")

    async def fail(db, event):
        raise RuntimeError(PROBE)

    monkeypatch.setattr(reports, "append_event", fail)
    rejected(await send("POST", path, json={}), 500, "INTERNAL_ERROR")
    async with engine.begin() as db:
        assert not events and not await db.scalar(text("SELECT count(*) FROM agent_tasks WHERE agent_kind='reporter'"))
        await db.execute(text("UPDATE evaluations SET student_id='s2'"))
    rejected(await send("POST", path, json={}), 403, "FORBIDDEN")
    assert PROBE not in caplog.text


async def test_revoke_after_session_lock(report_ready):
    send, engine, path, _, _, events = report_ready
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as db:
        holder = await db.scalar(text("SELECT pg_backend_pid()"))
        await db.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
        pending = group.create_task(send("POST", path, "t1", json={}))
        await wait_for_block(db, holder, "transactionid", pending)
    rejected(pending.result(), 403, "FORBIDDEN")
    assert not events
    assert (await send("POST", path, "t2", json={})).status_code == 202
    rejected(await send("POST", path, "t1", json={}), 403, "FORBIDDEN")
    assert events == ["task.queued"]


async def test_running_requeued_and_failed_replay(report_ready):
    send, engine, path, grade, factory, events = report_ready
    original = (await send("POST", path, "t1", json={})).json()
    claim, _ = await worker.claim_one(factory)
    running = (await send("POST", path, json={})).json()["task"]
    assert running["status"] == "running" and running["started_at"] and running["result"] is None
    assert await worker._fail(factory, claim=claim)
    delayed = (await send("POST", path, json={})).json()["task"]
    assert delayed["status"] == "queued" and delayed["finished_at"] is None
    async with engine.begin() as db:
        await db.execute(text("UPDATE agent_tasks SET finished_at=now()-interval '1 minute' WHERE agent_kind='reporter'"))
    current, _ = await worker.claim_one(factory)
    assert await worker._fail(factory, claim=current, timeout=True)
    failed = (await send("POST", path, json={})).json()
    assert failed["report_id"] == original["report_id"] and failed["task"]["status"] == "failed"
    assert failed["task"]["error_code"] == "AGENT_TIMEOUT" and failed["task"]["result"] is None
    assert not await worker.run_once(factory)
    assert events == ["task.queued", "task.running", "task.queued", "task.running", "task.failed"]
    async with engine.begin() as db:
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        await db.execute(text("UPDATE agent_tasks SET input_json='{}' WHERE agent_kind='reporter'"))
    rejected(await send("POST", path, json={}), 409, "IDEMPOTENCY_CONFLICT")


@pytest.mark.parametrize("change,status,code", [
    ("UPDATE classes SET status='archived' WHERE class_id='a'", 409, "CONFLICT"),
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", 403, "FORBIDDEN"),
    ("UPDATE evaluations SET status='confirmed'", 409, "REPORT_LOCKED"),
    ("UPDATE evaluations SET comment_text=NULL", 500, "INTERNAL_ERROR"),
    ("DELETE FROM evaluations", 404, "NOT_FOUND"),
])
async def test_unavailable_grade(report_ready, change, status, code):
    send, engine, path, _, _, events = report_ready
    async with engine.begin() as db:
        assert (await db.execute(text(change))).rowcount == 1
    for actor in ("s1", "t1"):
        rejected(await send("POST", path, actor, json={}), status, code)
    async with engine.connect() as db:
        assert not events and not await db.scalar(text("SELECT count(*) FROM agent_tasks WHERE agent_kind='reporter'"))
