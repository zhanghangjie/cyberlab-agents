"""E2a: committed running tasks, worker role, atomic grade and quota release."""
import asyncio
import json
from datetime import timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from test_classes import classes_api as classes_api
from test_log_evaluation import HIDDEN, ITEMS, STAMP
from test_log_session_concurrency import wait_for_block
from test_log_session_start import START, log_api as log_api, set_limit

from cyberlab.dispatcher.handlers import log_evaluation as handler

TASK = "tsk_" + "1" * 26
EID = "evl_" + "1" * 26
WEIGHTS = dict(practical=0.4, innovation=0.3, teamwork=0.2, literacy=0.1)


@pytest.fixture
async def claimed(log_api, migrated_database, monkeypatch):
    send, engine, (first, second) = log_api
    await set_limit(send, 1)
    response = await send("POST", START, json=dict(assignment_id=first, client_request_id="complete-1"))
    sid = response.json()["session"]["session_id"]
    async with engine.begin() as db:
        await db.execute(text("UPDATE sessions SET status='completing', end_reason='student_end'"))
        await db.execute(text("UPDATE sim_runs SET ended_at=now()"))
        await db.execute(text("UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden}',CAST(:h AS jsonb)) "
                              "WHERE scenario_id='logs'"), {"h": json.dumps(HIDDEN)})
        started = await db.scalar(text("""
            INSERT INTO agent_tasks(task_id,session_id,requester_id,agent_kind,task_kind,status,attempts,
                                    started_at,idempotency_key,input_json,timeout_seconds)
            VALUES (:task,:sid,'s1','evaluator','agent_run','running',1,now(),:key,CAST(:payload AS jsonb),30)
            RETURNING started_at
        """), dict(task=TASK, sid=sid, key="log-evaluation:" + sid, payload=json.dumps(dict(session_id=sid))))
        await db.execute(text("""
            INSERT INTO policy_events(policy_event_id,session_id,student_id,stage,decision,rule_id,input_digest)
            VALUES ('a',:sid,'s1','pre','block','r','h'), ('b',:sid,'s1','post','mask','r','h'),
                   ('c',:sid,'s1','pre','allow','r','h')
        """), {"sid": sid})
    worker = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    notices = []

    async def observe(seq):
        async with engine.connect() as conn:
            notices.append((seq, await conn.scalar(text("SELECT status FROM sessions WHERE session_id=:sid"),
                                                   {"sid": sid})))

    async def finish(attempt=1, token=started):
        async with AsyncSession(worker) as db:
            return await handler.complete_log_task(db, TASK, attempt, token)

    async def start():
        return (await send("POST", START, json=dict(assignment_id=second, client_request_id="complete-2"))).status_code

    monkeypatch.setattr(handler.bus, "notify_committed", observe)
    try:
        yield engine, finish, start, notices, started
    finally:
        await worker.dispose()


@pytest.mark.parametrize("submitted", [False, True])
async def test_finish_releases_one_slot(claimed, submitted):
    engine, finish, start, notices, started = claimed
    if submitted:
        async with engine.begin() as db:
            sub = dict(version=1, submission_id="sub_" + "0" * 26, client_seq=1, items=ITEMS)
            await db.execute(text("UPDATE sim_runs SET status='submitted',state_json=state_json || CAST(:p AS jsonb)"),
                             {"p": json.dumps(dict(submission=sub, submitted_at=STAMP))})
            await db.execute(text("INSERT INTO weight_configs(weight_config_id,scope,class_id,config_json,version) "
                                  "VALUES ('class1','class','a',CAST(:cfg AS jsonb),1)"), {"cfg": json.dumps(WEIGHTS)})
    assert not await finish(2) and not await finish(token=started - timedelta(seconds=1))
    assert not notices and await start() == 429
    assert await finish() and not await finish()
    async with engine.connect() as db:
        ev = (await db.execute(text("SELECT * FROM evaluations"))).mappings().one()
        assert ev["evaluation_id"] == EID and ev["status"] == ("auto_draft" if submitted else "missing_evidence")
        assert ev["weighted_total"] is None and ev["process_penalty"] == 7
        assert ev["evidence_refs"]["degraded"] and "canary" not in str(ev)
        if submitted:
            assert float(ev["practical_score"]) == 68.33 and ev["weight_config_id"] == "class1"
            assert ev["weights_snapshot"] == WEIGHTS
        else:
            assert ev["practical_score"] is None and ev["evidence_refs"]["missing_items"] == ["submission"]
            assert ev["weight_config_id"].startswith("wgt_")
        assert (await db.execute(text("SELECT status, output_json FROM agent_tasks"))).one() == (
            "succeeded", {"evaluation_id": EID})
        rows = (await db.execute(text("SELECT seq,event_type FROM events ORDER BY seq DESC LIMIT 3"))).all()[::-1]
        assert [r.event_type for r in rows] == ["evaluation." + ev["status"], "session.completed", "task.succeeded"]
        assert notices == [(r.seq, "completed") for r in rows]
    assert await start() == 202


@pytest.mark.parametrize("failure", [
    "json_null",
    "event", "owner", "input", "expired", "penalty", "priority", "retries", "timeout", "output", "finished", "error",
])
async def test_failure_preserves_slot(claimed, monkeypatch, failure):
    engine, finish, start, notices, token = claimed
    changes = {
        "owner": "UPDATE agent_tasks SET requester_id='s2'",
        "input": "UPDATE agent_tasks SET input_json='{}'",
        "priority": "UPDATE agent_tasks SET priority=4",
        "retries": "UPDATE agent_tasks SET max_attempts=3",
        "timeout": "UPDATE agent_tasks SET timeout_seconds=31",
        "output": "UPDATE agent_tasks SET output_json='{}'",
        "json_null": "UPDATE agent_tasks SET output_json='null'::jsonb",
        "finished": "UPDATE agent_tasks SET finished_at=now()",
        "error": "UPDATE agent_tasks SET error_code='INTERNAL_ERROR'",
        "expired": "UPDATE agent_tasks SET started_at=started_at-interval '1 minute'",
        "penalty": """UPDATE system_config SET config_json='{"block_weight": 30,"mask_weight": 2,"cap": 40}'
                      WHERE config_key='evaluation.process_penalty'""",
    }
    if failure == "event":
        append = handler.append_event

        async def reject(db, event):
            sequence = await append(db, event)
            if event.event_type == "task.succeeded":
                raise ValueError
            return sequence

        monkeypatch.setattr(handler, "append_event", reject)
    else:
        async with engine.begin() as db:
            await db.execute(text(changes[failure]))
        if failure == "expired":
            token -= timedelta(minutes=1)
    with pytest.raises(TimeoutError if failure == "expired" else ValueError):
        await finish(token=token)
    async with engine.connect() as db:
        assert not await db.scalar(text("SELECT count(*) FROM evaluations"))
        assert await db.scalar(text("SELECT status FROM agent_tasks")) == "running"
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type='session.completed'"))
    assert not notices and await start() == 429


async def test_same_claim_only_one_commit(claimed, monkeypatch):
    engine, finish, start, notices, _ = claimed
    entered = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    assess = handler.assess_log_session

    async def pause(db, sid):
        entered.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
        await release.wait()
        return await assess(db, sid)

    monkeypatch.setattr(handler, "assess_log_session", pause)
    async with asyncio.timeout(10), engine.connect() as reader:
        winner = asyncio.create_task(finish())
        holder = await entered
        waiter = asyncio.create_task(finish())
        await wait_for_block(reader, holder, "transactionid", waiter)
        assert not notices and await start() == 429
        release.set()
        assert await winner
        with pytest.raises(DBAPIError) as exc:
            await waiter
        assert exc.value.orig.sqlstate == "40001"
        assert len(notices) == 3 and await reader.scalar(text("SELECT count(*) FROM evaluations")) == 1
