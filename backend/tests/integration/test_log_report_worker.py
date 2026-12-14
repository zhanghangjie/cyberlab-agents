"""R-057: real report dispatch alongside the evaluator, with independent recovery."""
import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_classes import classes_api as classes_api
from test_log_end import END, practice as practice
from test_log_report import RID, TASK, report_claim as report_claim
from test_log_session_start import START, log_api as log_api

from cyberlab.dispatcher import worker


@pytest.fixture
async def report_queue(report_claim, monkeypatch):
    engine, service, _, grade, _, _ = report_claim
    async with engine.begin() as db:
        await db.execute(text("""UPDATE agent_tasks SET status='queued', attempts=0,
            started_at=NULL WHERE agent_kind='reporter'"""))
    events = []

    async def observe(seq):
        async with engine.connect() as db:
            events.append(await db.scalar(text("SELECT event_type FROM events WHERE seq=:seq"), dict(seq=seq)))

    monkeypatch.setattr(worker.bus, "notify_committed", observe)
    return engine, async_sessionmaker(service), grade, events


async def state(engine):
    async with engine.connect() as db:
        return (await db.execute(text("""
            SELECT status, attempts, error_code FROM agent_tasks WHERE task_id=:id
        """), dict(id=TASK))).one()


async def test_ordered_mixed_queue(report_queue, practice):
    engine, factory, grade, events = report_queue
    send, _, _, _, another = practice
    assert await another() == 202
    async with engine.connect() as db:
        sid = await db.scalar(text("SELECT session_id FROM sessions WHERE status='active'"))
    assert (await send("POST", f"{START}/{sid}/end", json=END)).status_code == 202
    events.clear()
    assert await worker.run_once(factory)
    assert events == ["task.running", "report.draft", "task.succeeded"]
    assert await state(engine) == ("succeeded", 1, None)
    assert await worker.run_once(factory) and not await worker.run_once(factory)
    assert events[3:] == ["task.running", "evaluation.missing_evidence", "session.completed", "task.succeeded"]
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT report_id, evaluation_id FROM reports"))).one() == (
            RID, grade["evaluation_id"])
        assert await db.scalar(text("SELECT count(*) FROM evaluations")) == 2


@pytest.mark.parametrize("damage", [
    "task_kind='agent_run'", "idempotency_key='other'", "priority=4", "timeout_seconds=31",
    """input_json=input_json || '{"report_version":true}'""",
    """input_json=input_json || '{"report_version":1.0}'""",
    """input_json=input_json || '{"report_version":"1"}'""",
    """input_json=input_json || '{"extra":"private-probe"}'""",
    """input_json=input_json || '{"report_id":"other"}'""",
    """input_json=input_json || '{"evaluation_id":"other"}'""",
])
async def test_skip_unbound_claim_and_recovery(report_queue, damage):
    engine, factory, _, events = report_queue
    async with engine.begin() as db:
        await db.exec_driver_sql("UPDATE agent_tasks SET " + damage + " WHERE agent_kind='reporter'")
    assert not await worker.run_once(factory)
    assert await state(engine) == ("queued", 0, None)
    async with engine.begin() as db:
        await db.execute(text("""UPDATE agent_tasks SET status='running', attempts=1,
            started_at=now()-interval '1 minute' WHERE agent_kind='reporter'"""))
    assert not await worker.run_once(factory)
    await worker.recover_on_restart(factory)
    assert await state(engine) == ("running", 1, None) and not events


async def test_execution_revocation_and_retry(report_queue, monkeypatch, caplog):
    engine, factory, grade, events = report_queue
    complete = worker.complete_log_report

    async def replace_teacher(db, *claim):
        async with engine.begin() as writer:
            await writer.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
        return await complete(db, *claim)

    with monkeypatch.context() as patch:
        patch.setattr(worker, "complete_log_report", replace_teacher)
        assert await worker.run_once(factory)

    async def fail(db, *claim):
        raise ValueError("private-probe")

    monkeypatch.setattr(worker, "complete_log_report", fail)
    for attempt, delay in enumerate((1, 3), 1):
        assert await state(engine) == ("queued", attempt, "INTERNAL_ERROR")
        async with engine.begin() as db:
            await db.execute(text("UPDATE agent_tasks SET finished_at=now() WHERE agent_kind='reporter'"))
        assert not await worker.run_once(factory)
        async with engine.begin() as db:
            await db.execute(text("""UPDATE agent_tasks SET finished_at=now()-:n*interval '1 second'
                WHERE agent_kind='reporter'"""), dict(n=delay))
        assert await worker.run_once(factory)
    assert await state(engine) == ("failed", 3, "INTERNAL_ERROR")
    assert events == ["task.running", "task.queued"] * 2 + ["task.running", "task.failed"]
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        assert await db.scalar(text("SELECT status FROM sessions")) == "completed"
        assert not await db.scalar(text("SELECT count(*) FROM reports"))
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE payload_json::text LIKE '%private-probe%'"))
    assert "private-probe" not in caplog.text


async def test_mutual_exclusion_restart_and_timeout(report_queue):
    engine, factory, grade, events = report_queue
    async with engine.begin() as db:
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:sid),hashtext('reporter'))"),
                         dict(sid=grade["session_id"]))
        assert not await worker.claim_one(factory)
    async with engine.begin() as db:
        await db.execute(text("SELECT task_id FROM agent_tasks WHERE agent_kind='reporter' FOR UPDATE"))
        assert not await worker.claim_one(factory)
    both = await asyncio.gather(worker.claim_one(factory), worker.claim_one(factory))
    assert both.count(None) == 1
    stale, _ = next(item for item in both if item)
    await worker.recover_on_restart(factory)
    current, _ = await worker.claim_one(factory)
    assert current.attempts == 2 and not await worker._fail(factory, claim=stale)
    async with factory() as db:
        assert not await worker.complete_log_report(db, *stale)
    async with engine.begin() as db:
        await db.execute(text("""UPDATE agent_tasks SET started_at=now()-interval '1 minute'
            WHERE agent_kind='reporter'"""))
    assert await worker.run_once(factory)
    assert await state(engine) == ("failed", 2, "AGENT_TIMEOUT")
    assert events == ["task.running", "task.queued", "task.running", "task.failed"]
