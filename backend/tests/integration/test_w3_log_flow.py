"""One continuous W3 synthetic-log practice, quota and teacher verification regression."""
import asyncio
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from test_classes import classes_api as classes_api
from test_log_end import END, FULL
from test_log_evaluation import HIDDEN
from test_log_session_concurrency import body
from test_log_session_start import START, counts, log_api as log_api, set_limit
from test_session_list import page
from test_teacher_review_api import REVIEW
from test_weights import BODY, CLASS, OTHER, VALUES

from cyberlab.dispatcher import worker

EVENTS = [
    "session.started", "log.submitted", "session.completing", "task.queued", "task.running",
    "evaluation.auto_draft", "session.completed", "task.succeeded", "task.queued", "task.running",
    "report.draft", "task.succeeded", "report.student_confirmed", "evaluation.teacher_reviewed",
    "evaluation.confirmed",
]


def limited(response):
    assert response.status_code == 429 and response.headers["Retry-After"] == "1"
    error = response.json()["error"]
    assert error["code"] == "QUOTA_EXCEEDED" and error["details"] == {"scope": "active_sessions"}


async def compete(send, engine, assignments):
    # Hold the existing student gate until both HTTP requests are waiting. Let PostgreSQL choose the winner.
    requests = [body(aid, f"w3-request-{i}") for i, aid in enumerate(assignments)]
    async with asyncio.timeout(10), asyncio.TaskGroup() as group, engine.begin() as db:
        await db.execute(text("SELECT pg_advisory_xact_lock(hashtext('sessions.student'),hashtext('s1'))"))
        pending = [group.create_task(send("POST", START, json=item)) for item in requests]
        while await db.scalar(text("""
            SELECT count(*) FROM pg_locks held JOIN pg_locks waiting
              USING (locktype, database, classid, objid, objsubid)
            WHERE held.locktype='advisory' AND held.pid=pg_backend_pid() AND held.granted AND NOT waiting.granted
        """)) != 2:
            assert not any(task.done() for task in pending)
        assert await counts(engine) == (0, 0, 0, 0, 0)
    results = sorted(((task.result(), item) for task, item in zip(pending, requests)), key=lambda r: r[0].status_code)
    (accepted, winner), (denied, retry) = results
    assert accepted.status_code == 202
    limited(denied)
    session = accepted.json()["session"]
    assert session["assignment_id"] == winner["assignment_id"] and session["attempt_no"] == 1
    assert await counts(engine) == (1, 1, 1, 0, 0)
    return session, retry


async def set_weights(send, values):
    url = "/api/v1" + CLASS
    changed = await send("PUT", url, "t1", json=BODY | {"config_json": values})
    assert changed.status_code == 200 and changed.json()["config_json"] == values
    assert (await send("GET", url, "t1")).json() == changed.json()
    return changed.json()["weight_config_id"]


async def submit(send, session):
    root = START + "/" + session["session_id"]
    data = await send("GET", root + "/log-analysis/dataset")
    assert data.status_code == 200 and data.json()["entries"] and "hidden-canary" not in data.text
    url = root + "/log-analysis/submissions"
    submitted = await send("POST", url, json=FULL)
    assert submitted.status_code == 201 and (await send("GET", url, "t1")).json() == submitted.json()
    assert (await send("GET", url, "t2")).status_code == 403
    ending = await send("POST", root + "/end", json=END)
    assert ending.status_code == 202 and ending.json()["status"] == "completing"
    return root


async def verify(send, engine, factory, session, config_id, weights, total):
    sid = session["session_id"]
    root = START + "/" + sid
    visible = await page(send, "t1", student_id="s1", assignment_id=session["assignment_id"], status="completed")
    assert [item["session_id"] for item in visible["items"]] == [sid]
    card = (await send("GET", root + "/evaluation", "t1")).json()
    assert card["scores"]["practical"] == 100 and card["weights_snapshot"] == weights
    assert card["version"] == 1 and card["weighted_total"] is None
    detail = "/api/v1/evaluations/" + card["evaluation_id"]
    queued = await send("POST", root + "/reports", json={})
    assert queued.status_code == 202 and await worker.run_once(factory)
    report = (await send("GET", root + "/report")).json()
    assert report["report_id"] == queued.json()["report_id"] and report["report_status"] == "draft"
    confirm = "/api/v1/reports/" + report["report_id"] + "/confirm"
    assert (await send("POST", confirm, "t1")).status_code == 403
    frozen = await send("POST", confirm)
    assert frozen.status_code == 200 and frozen.json() == report | {"report_status": "student_confirmed"}
    for path in (root + "/report", detail, root + "/evaluation"):
        assert (await send("GET", path, "t2")).status_code == 403
    review = detail + "/teacher-review"
    assert (await send("POST", review, "t2", json=REVIEW)).status_code == 403
    final = await send("POST", review, "t1", json=REVIEW)
    assert final.status_code == 200 and final.json()["weighted_total"] == total
    assert final.json()["weights_snapshot"] == weights and final.json()["status"] == "confirmed"
    assert (await send("GET", detail)).json() == (await send("GET", root + "/evaluation", "t1")).json() == final.json()
    assert (await send("GET", root + "/report", "t1")).json() == frozen.json()
    async with engine.connect() as db:
        row = (await db.execute(text("""
            SELECT e.weight_config_id,e.weighted_total,r.teacher_id,r.revision_kind,r.old_scores_json,r.new_scores_json
            FROM evaluations e JOIN evaluation_revisions r USING(evaluation_id) WHERE e.session_id=:sid
        """), dict(sid=sid))).one()
        assert row[:4] == (config_id, total, "t1", "initial_review")
        assert row.old_scores_json["weights_snapshot"] == row.new_scores_json["weights_snapshot"] == weights
        assert row.old_scores_json["weighted_total"] is None and row.new_scores_json["weighted_total"] == total
        assert (await db.execute(text("SELECT event_type FROM events WHERE session_id=:sid ORDER BY seq"),
                                 dict(sid=sid))).scalars().all() == EVENTS


async def test_w3_log_flow(log_api, migrated_database):
    # log_api publishes two assignments via the teacher API and verifies the student's list.
    send, engine, assignments = log_api
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden}',CAST(:h AS jsonb)) "
                              "WHERE scenario_id='logs'"), dict(h=json.dumps(HIDDEN)))
    visible = await send("GET", "/api/v1/scenarios")
    assert visible.status_code == 200 and [item["scenario_id"] for item in visible.json()["items"]] == ["logs"]
    assert "hidden-canary" not in visible.text
    assert (await send("GET", "/api/v1/scenarios/logs", "s3")).status_code == 403
    await set_limit(send, 1)
    original = await set_weights(send, VALUES)
    first, retry = await compete(send, engine, assignments)
    root = await submit(send, first)
    async with engine.connect() as db:
        before = await db.scalar(text("SELECT count(*) FROM events"))
        limited(await send("POST", START, json=retry))
        assert await db.scalar(text("SELECT count(*) FROM events")) == before
        state = await db.execute(text("SELECT s.status,t.status FROM sessions s JOIN agent_tasks t USING(session_id)"))
        assert state.one() == ("completing", "queued")
        assert not await db.scalar(text("SELECT count(*) FROM evaluations"))
    assert await counts(engine) == (1, 1, 1, 0, 1)
    service = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    factory = async_sessionmaker(service)
    try:
        assert await worker.run_once(factory)
        assert (await send("GET", root + "/evaluation")).json()["weights_snapshot"] == VALUES
        replacement = await set_weights(send, OTHER)
        assert replacement != original
        admitted = await send("POST", START, json=retry)
        assert admitted.status_code == 202
        second = admitted.json()["session"]
        assert second["assignment_id"] == retry["assignment_id"] and second["attempt_no"] == 1
        assert second["session_id"] != first["session_id"] and await counts(engine) == (2, 2, 2, 0, 1)
        await submit(send, second)
        assert await worker.run_once(factory)
        # The same 100 practical and three 80 manual scores distinguish both real snapshots.
        await verify(send, engine, factory, first, original, VALUES, 88)
        await verify(send, engine, factory, second, replacement, OTHER, 86)
        assert not await worker.run_once(factory)
        async with engine.connect() as db:
            assert await db.scalar(text("SELECT count(*) FROM sessions WHERE status='completed'")) == 2
            assert await db.scalar(text("SELECT count(*) FROM agent_tasks WHERE status='succeeded'")) == 4
            assert await db.scalar(text("SELECT count(*) FROM reports WHERE status='student_confirmed'")) == 2
    finally:
        await service.dispose()
