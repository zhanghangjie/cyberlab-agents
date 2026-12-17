"""R-054 real queue claims, retries and isolated restart recovery."""
import asyncio

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_classes import classes_api as classes_api
from test_log_completion import claimed as claimed
from test_log_session_start import log_api as log_api

from cyberlab.common.db.repositories.tasks import log_task
from cyberlab.dispatcher import worker


@pytest.fixture
async def queue(claimed, migrated_database):
    engine, _, _, notices, _ = claimed
    service = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    factory = async_sessionmaker(service)
    try:
        async with factory.begin() as db:
            sid = await db.scalar(text("DELETE FROM agent_tasks RETURNING session_id"))
            db.add(log_task(sid, "s1"))
        yield factory, engine, notices
    finally:
        await service.dispose()


async def state(engine):
    async with engine.connect() as db:
        return (await db.execute(text("SELECT status, attempts, error_code FROM agent_tasks"))).one()


async def test_claim_once_and_notify_after_commit(queue):
    factory, engine, notices = queue
    async with engine.begin() as db:
        await db.execute(text("SELECT task_id FROM agent_tasks FOR UPDATE"))
        assert not await worker.run_once(factory)
    assert not notices
    results = await asyncio.gather(worker.run_once(factory), worker.run_once(factory))
    assert sorted(results) == [False, True]
    assert await state(engine) == ("succeeded", 1, None)
    async with engine.connect() as db:
        rows = (await db.execute(text("SELECT seq,event_type FROM events ORDER BY seq DESC LIMIT 4"))).all()[::-1]
    assert [r.event_type for r in rows] == [
        "task.running", "evaluation.missing_evidence", "session.completed", "task.succeeded"]
    assert notices == [(r.seq, "completed" if i else "completing") for i, r in enumerate(rows)]


@pytest.mark.parametrize("change", [
    "UPDATE agent_tasks SET idempotency_key='other'",
    "UPDATE agent_tasks SET input_json='{}'",
    "UPDATE agent_tasks SET agent_kind='profile'",
    "UPDATE agent_tasks SET requester_id='s2'",
    "UPDATE scenarios SET kind='web_attack', image_ref='demo' WHERE scenario_id='logs'",
])
async def test_skip_unrelated_tasks(queue, change):
    factory, engine, notices = queue
    async with engine.begin() as db:
        await db.execute(text(change))
    assert not await worker.run_once(factory)
    assert not notices and await state(engine) == ("queued", 0, None)


@pytest.mark.parametrize("running,damage", [
    *[(running, damage) for running in (False, True) for damage in (
        "priority=4", "max_attempts=3", "timeout_seconds=31", "output_json='{}'",
        "output_json='null'::jsonb",
    )],
    (False, "started_at=now()"), (False, "error_code='AGENT_TIMEOUT'"),
    (True, "finished_at=now()"), (True, "error_code='INTERNAL_ERROR'"), (True, "attempts=0"),
])
async def test_invalid_evaluation_is_never_claimed_or_recovered(queue, running, damage):
    factory, engine, notices = queue
    snapshot = text("SELECT t.*, (SELECT count(*) FROM events) AS event_count FROM agent_tasks t")
    async with engine.begin() as db:
        if running:
            await db.execute(text("""UPDATE agent_tasks SET status='running', attempts=1,
                started_at=now()-interval '1 minute'"""))
        await db.exec_driver_sql("UPDATE agent_tasks SET " + damage)
        before = (await db.execute(snapshot)).one()
    if running:
        claim = worker.Claim(before.task_id, before.attempts, before.started_at)
        assert not await worker._fail(factory, claim=claim)
    assert not await worker.run_once(factory)
    await worker.recover_on_restart(factory)
    async with engine.connect() as db:
        assert (await db.execute(snapshot)).one() == before
    assert not notices


async def test_retry_delays_and_exhaustion(queue, caplog):
    factory, engine, notices = queue
    async with engine.begin() as db:
        await db.execute(text("UPDATE sim_runs SET seed='invalid-canary'"))
    for attempt, delay in enumerate((1, 3), 1):
        assert await worker.run_once(factory)
        assert await state(engine) == ("queued", attempt, "INTERNAL_ERROR")
        async with engine.begin() as db:
            await db.execute(text("UPDATE agent_tasks SET finished_at=now()+interval '1 minute'"))
        assert not await worker.run_once(factory)
        async with engine.begin() as db:
            await db.execute(text("UPDATE agent_tasks SET finished_at=now()-:delay * interval '1 second'"),
                             {"delay": delay})
    assert await worker.run_once(factory)
    assert not await worker.run_once(factory)
    assert await state(engine) == ("failed", 3, "INTERNAL_ERROR")
    assert "invalid-canary" not in caplog.text and len(notices) == 6
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT status FROM sessions")) == "completing"
        assert not await db.scalar(text("SELECT count(*) FROM evaluations"))


async def test_recover_only_exclusive_and_reject_late_failures(queue):
    factory, engine, notices = queue
    stale, _ = await worker.claim_one(factory)
    assert not await worker.run_once(factory)
    await worker.recover_on_restart(factory)
    current, _ = await worker.claim_one(factory)
    assert current.attempts == 2 and not await worker._fail(factory, claim=stale)
    async with factory() as db:
        assert not await worker.complete_log_task(db, *stale)
    async with engine.begin() as db:
        await db.execute(text("UPDATE agent_tasks SET status='cancelled', finished_at=now()"))
    assert not await worker._fail(factory, claim=current)
    assert await state(engine) == ("cancelled", 2, None) and len(notices) == 3


async def test_watchdog(queue):
    factory, engine, _ = queue
    await worker.claim_one(factory)
    async with engine.begin() as db:
        await db.execute(text("UPDATE agent_tasks SET started_at=now()-interval '1 minute'"))
    assert await worker.run_once(factory)
    assert await state(engine) == ("failed", 1, "AGENT_TIMEOUT")


async def test_event_rollback(queue, monkeypatch):
    factory, engine, notices = queue
    append = worker.append_event

    async def fail(db, event):
        await append(db, event)
        raise ValueError

    monkeypatch.setattr(worker, "append_event", fail)
    with pytest.raises(ValueError):
        await worker.run_once(factory)
    assert not notices and await state(engine) == ("queued", 0, None)
    async with engine.connect() as db:
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type='task.running'"))


async def test_loop_role_and_notification_loss(queue, monkeypatch):
    factory, engine, _ = queue
    stop = asyncio.Event()
    with pytest.raises(PermissionError):
        await worker.run_worker(async_sessionmaker(engine), stop)

    async def missed(seq):
        stop.set()
        raise RuntimeError

    monkeypatch.setattr(worker.bus, "notify_committed", missed)
    async with asyncio.timeout(5):
        await worker.run_worker(factory, stop)
    assert await state(engine) == ("succeeded", 1, None)


async def test_restart_excludes_live_workers(queue, monkeypatch):
    factory, engine, notices = queue
    entered = asyncio.Queue()
    stop = asyncio.Event()

    async def pause(factory):
        entered.put_nowait(True)
        await stop.wait()
        return False

    monkeypatch.setattr(worker, "_run_once", pause)
    async with asyncio.timeout(10), asyncio.TaskGroup() as group:
        first = group.create_task(worker.run_worker(factory, stop, exclusive_restart=True))
        await entered.get()
        group.create_task(worker.run_worker(factory, stop))
        await entered.get()  # the first worker downgraded its exclusive lock
        await worker.claim_one(factory)
        with pytest.raises(RuntimeError, match="Log worker active"):
            await worker.run_worker(factory, stop, exclusive_restart=True)
        first.cancel()
        with pytest.raises(asyncio.CancelledError):
            await first
        with pytest.raises(RuntimeError, match="Log worker active"):
            await worker.recover_on_restart(factory)
        assert await state(engine) == ("running", 1, None) and len(notices) == 1
        stop.set()
    await worker.recover_on_restart(factory)
    assert await state(engine) == ("queued", 1, "INTERNAL_ERROR")


@pytest.mark.parametrize("operation", [worker.claim_one, worker.run_once])
async def test_single_step_requires_worker(queue, operation):
    _, engine, notices = queue
    with pytest.raises(PermissionError):
        await operation(async_sessionmaker(engine))
    assert not notices and await state(engine) == ("queued", 0, None)


async def test_single_step_prevents_restart(queue, monkeypatch):
    factory, engine, _ = queue
    entered, resume = asyncio.Event(), asyncio.Event()
    complete = worker.complete_log_task

    async def pause(*args):
        entered.set()
        await resume.wait()
        return await complete(*args)

    monkeypatch.setattr(worker, "complete_log_task", pause)
    async with asyncio.timeout(10), asyncio.TaskGroup() as group:
        group.create_task(worker.run_once(factory))
        await entered.wait()
        with pytest.raises(RuntimeError, match="Log worker active"):
            await worker.recover_on_restart(factory)
        assert await state(engine) == ("running", 1, None)
        resume.set()
    assert await state(engine) == ("succeeded", 1, None)


@pytest.mark.parametrize("running", [False, True])
async def test_lost_guard_during_exclusive_restart(queue, running):
    factory, engine, notices = queue
    async with worker._guard(factory, False) as guard:
        if running:
            claim, _ = await worker._claim_one(factory)
        await guard.close()  # connection lost between heartbeat and transaction
        async with factory.begin() as other:
            assert await other.scalar(text(f"SELECT pg_try_advisory_xact_lock({worker.WORKER_KEY})"))
            if running:
                async with factory() as db:
                    assert not await worker.complete_log_task(db, *claim)
                assert not await worker._fail(factory, claim=claim)
                assert await state(engine) == ("running", 1, None) and len(notices) == 1
            else:
                assert not await worker._claim_one(factory)
                assert await state(engine) == ("queued", 0, None) and not notices
