"""D7b latest submission through the registered app and independent SQL connections."""
import asyncio

import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_session_concurrency import wait_for_block
from test_log_session_start import START, log_api as log_api
from test_session_list import create

from cyberlab.api.v1 import sessions
from cyberlab.domain import log_analysis
from cyberlab.events import bus

NOTE = "private-campus-notes"


def body(seq=2, when="2026-03-01T09:00:00+08:00"):
    return dict(client_seq=seq, suspicious_sources=[], timeline=[dict(
        occurred_at=when, source_ip="192.0.2.12", event_type="visit", description="Library",
    )], remediation=[], notes=NOTE)


@pytest.fixture
async def exercise(log_api, monkeypatch):
    send, engine, (a, _) = log_api
    session = await create(send, a)
    notices = []
    monkeypatch.setattr(bus, "notify_committed", notices.append)
    yield send, engine, f"{START}/{session['session_id']}/log-analysis/submissions", notices


async def events(engine):
    async with engine.connect() as db:
        return (await db.execute(text("""
            SELECT seq, payload_json FROM events WHERE event_type='log.submitted' ORDER BY seq
        """))).all()


async def test_submit_latest_and_replay(exercise, caplog):
    send, engine, path, notices = exercise
    assert (await send("GET", path)).status_code == 404
    first = await send("POST", path, json=body())
    assert first.status_code == 201
    result = first.json()
    assert result["version"] == 1 and result["submission_id"].startswith("sub_")
    assert result["timeline"][0]["occurred_at"] == "2026-03-01T01:00:00Z"
    assert result["notes"] == NOTE and "client_seq" not in result
    for actor in ("t1", "a1", "s1"):
        assert (await send("GET", path, actor)).json() == result
    replay = await send("POST", path, json=body(when="2026-03-01T01:00:00Z"))
    assert replay.status_code == 201 and replay.json() == result
    for changed in (body(1), body() | {"notes": "revised"}):
        error = await send("POST", path, json=changed)
        assert error.status_code == 409 and error.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
        assert NOTE not in error.text
    new = body(8)
    del new["notes"]
    latest = (await send("POST", path, json=new)).json()
    assert latest["version"] == 2 and latest["submission_id"] != result["submission_id"]
    assert latest["notes"] is None and (await send("GET", path, "t1")).json() == latest
    assert (await send("POST", path, json=new | {"notes": None})).json() == latest
    rows = await events(engine)
    assert len(rows) == 2 and notices == [row.seq for row in rows]
    for row, expected in zip(rows, [result, latest]):
        assert set(row.payload_json) == {"session_id", "sim_run_id", "version", "submitted_at"}
        assert all(row.payload_json[key] == expected[key] for key in ("session_id", "sim_run_id", "version"))
    async with engine.connect() as db:
        state = await db.scalar(text("SELECT state_json FROM sim_runs WHERE status='submitted'"))
        assert state["submission"]["client_seq"] == 8 and NOTE not in str(state)
        assert await db.scalar(text("SELECT status FROM sessions")) == "active"
    assert NOTE not in caplog.text


async def test_submission_validation_and_scope(exercise, caplog):
    send, engine, path, notices = exercise
    for bad in (body(True), body(0), body(1.0), body("2"), body(when=0), body(when="2026-03-01T00:00:00"),
                body(when="2026-03-01T00:00:00+01:70"), body() | {NOTE: "extra"}):
        error = await send("POST", path, json=bad)
        assert error.status_code == 400 and NOTE not in error.text
    for actor in ("t1", "t2", "a1", "s2"):
        assert (await send("POST", path, actor, json=body())).status_code == 403
    for actor in ("s2", "t2"):
        assert (await send("GET", path, actor)).status_code == 403
    assert NOTE not in caplog.text and not notices and not await events(engine)


async def test_submission_replay_without_asset(exercise, monkeypatch):
    send, engine, path, notices = exercise
    result = (await send("POST", path, json=body())).json()
    monkeypatch.setattr(log_analysis, "_ASSETS", {})
    assert (await send("GET", path)).json() == result
    assert (await send("POST", path, json=body())).json() == result
    assert (await send("POST", path, json=body(4))).status_code == 503
    assert len(notices) == len(await events(engine)) == 1


@pytest.mark.parametrize("change,code", [
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", 403),
    ("UPDATE classes SET status='archived' WHERE class_id='a'", 403),
    ("UPDATE scenarios SET status='retired' WHERE scenario_id='logs'", 403),
    ("UPDATE sessions SET status='completing'", 409),
    ("UPDATE sim_runs SET state_json='{}'", 503),
])
async def test_waiting_submission_rechecks_scope(exercise, change, code):
    send, engine, path, notices = exercise
    result = (await send("POST", path, json=body())).json()
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as db:
        holder = await db.scalar(text("SELECT pg_backend_pid()"))
        assert (await db.execute(text(change))).rowcount > 0
        pending = group.create_task(send("POST", path, json=body()))
        await wait_for_block(db, holder, "transactionid", pending)
    assert pending.result().status_code == code
    if code != 503:
        assert (await send("GET", path)).json() == result
    assert len(notices) == len(await events(engine)) == 1


@pytest.mark.parametrize("same", [True, False])
async def test_concurrent_log_submissions(exercise, monkeypatch, same):
    send, engine, path, notices = exercise
    pending = asyncio.get_running_loop().create_future()
    release = asyncio.Event()
    append = sessions.append_event

    async def pause(tx, event):
        seq = await append(tx, event)
        if not pending.done():
            pending.set_result(await tx.scalar(text("SELECT pg_backend_pid()")))
            await release.wait()
        return seq

    monkeypatch.setattr(sessions, "append_event", pause)
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.connect() as db:
        first = group.create_task(send("POST", path, json=body()))
        holder = await pending
        second = group.create_task(send("POST", path, json=body(2 if same else 3)))
        await wait_for_block(db, holder, "transactionid", second)
        assert not await events(engine) and not notices
        release.set()
    assert first.result().status_code == second.result().status_code == 201
    assert first.result().json()["version"] == 1
    assert second.result().json()["version"] == len(notices) == len(await events(engine)) == (1 if same else 2)
    assert (await send("GET", path)).json() == second.result().json()


async def test_submission_rollback(exercise, monkeypatch, caplog):
    send, engine, path, notices = exercise
    append = sessions.append_event

    async def fail(tx, event):
        await append(tx, event)
        raise RuntimeError(NOTE)

    with monkeypatch.context() as fault:
        fault.setattr(sessions, "append_event", fail)
        response = await send("POST", path, json=body())
    assert response.status_code == 500 and response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert NOTE not in response.text and NOTE not in caplog.text
    assert not notices and not await events(engine)
    assert (await send("GET", path)).status_code == 404
    assert (await send("POST", path, json=body())).json()["version"] == 1


async def test_replay_normalizes_stored_time_without_rewriting(exercise):
    send, engine, path, notices = exercise
    first = await send("POST", path, json=body())
    assert first.status_code == 201
    async with engine.begin() as db:
        saved = await db.scalar(text("""
            UPDATE sim_runs SET state_json=jsonb_set(state_json, '{submission,items,timeline,0,occurred_at}',
                to_jsonb('2026-03-01T01:00:00+00:00'::text)) RETURNING state_json
        """))
    replay = await send("POST", path, json=body(when="2026-03-01T01:00:00Z"))
    assert replay.status_code == 201 and replay.json() == first.json()
    changed = await send("POST", path, json=body(when="2026-03-01T01:00:01Z"))
    assert changed.status_code == 409 and changed.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT state_json FROM sim_runs")) == saved
    assert len(notices) == len(await events(engine)) == 1


async def test_assess_committed_log_practice(exercise, migrated_database):
    import json

    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from cyberlab.dispatcher.handlers.log_evaluation import assess_log_session

    send, engine, path, notices = exercise
    sid = path.split("/")[-3]
    truth = dict(
        suspicious_sources=[dict(source_ip="192.0.2.15", reason="hidden-canary")],
        timeline_truth=[dict(event_id="private-01", occurred_at="2026-03-01T01:05:00Z",
                             source_ip="192.0.2.15", event_type="unavailable")],
        expected_remediation=[dict(action_code="review", target="/courses")],
    )
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden}',CAST(:h AS jsonb)) "
                              "WHERE scenario_id='logs'"), {"h": json.dumps(truth)})
    worker = create_async_engine(migrated_database.role_urls["cyberlab_worker"])

    async def assess():
        async with AsyncSession(worker) as db, db.begin():
            return await assess_log_session(db, sid)

    try:
        dataset = await send("GET", path.rsplit("/", 1)[0] + "/dataset")
        assert dataset.status_code == 200
        row = next(x for x in dataset.json()["entries"] if x["status"] == 503)
        missing = await assess()
        assert missing.practical_score is None and missing.missing_items == ["submission"]
        empty = await send("POST", path, json=body(1) | {"timeline": []})
        assert empty.status_code == 201 and (await assess()).practical_score == 0
        answer = body(2) | dict(
            suspicious_sources=[dict(source_ip=row["source_ip"], reason="service interruption")],
            timeline=[dict(occurred_at=row["ts"], source_ip=row["source_ip"],
                           event_type="unavailable", description="service interruption")],
            remediation=[dict(action_code="review", target=row["path"], description="check service")],
        )
        latest = await send("POST", path, json=answer)
        assert latest.status_code == 201 and latest.json()["version"] == 2
        assert (await send("GET", path, "t1")).json() == latest.json()
        assert (await assess()).practical_score == 100
        for response in (dataset, empty, latest, await send("GET", path)):
            assert all(key not in response.text for key in ("hidden-canary", "private-01", "practical_score"))
        assert len(notices) == len(await events(engine)) == 2
        async with engine.connect() as db:
            assert await db.scalar(text("SELECT status FROM sessions WHERE session_id=:sid"), {"sid": sid}) == "active"
            assert not await db.scalar(text("SELECT count(*) FROM evaluations"))
    finally:
        await worker.dispose()
