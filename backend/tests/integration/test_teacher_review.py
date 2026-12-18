"""R-059: initial-review transaction before connecting the write route."""
import asyncio

import pytest
from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_classes import classes_api as classes_api
from test_log_end import practice as practice
from test_log_session_concurrency import wait_for_block
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import report_ready as report_ready

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.common.db.repositories import teacher_review as review
from cyberlab.common.db.repositories.reports import ReportDenied
from cyberlab.db.models.events import Event
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH

MANUAL = dict(innovation=80, teamwork=80, literacy=80)


@pytest.fixture
async def attempt(draft):
    _, engine, _, _, _, grade, _ = draft
    eid = grade["evaluation_id"]
    factory = async_sessionmaker(engine)

    async def apply(actor="t1", version=1, keys=None):
        token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
        request = Request(dict(type="http", path=f"/api/v1/evaluations/{eid}/teacher-review",
                               headers=[(b"authorization", f"Bearer {token}".encode())]))
        async with factory.begin() as db:
            assert await db.scalar(text("SELECT current_user")) == "cyberlab_api"

            async def authenticate():
                return await deps.get_current_user(request, await deps._bearer(request), db)

            return await review.initial_review(db, await authenticate(), eid, authenticate, keys or [],
                                               version, MANUAL, None, "已核实，表现良好。")
    return apply


async def test_serial_initial_review_and_visibility(draft, attempt, monkeypatch):
    send, engine, _, confirm, _, grade, events = draft
    assert (await send("POST", confirm)).status_code == 200
    events.clear()
    pending = asyncio.get_running_loop().create_future()
    resume = asyncio.Event()
    append = review.append_event

    async def pause(db, event):
        seq = await append(db, event)
        if event.event_type == "evaluation.confirmed":
            pending.set_result(await db.scalar(text("SELECT pg_backend_pid()")))
            await resume.wait()
        return seq

    async def losing_request():
        with pytest.raises(ReportDenied, match="EVALUATION_VERSION_CONFLICT"):
            await attempt()

    monkeypatch.setattr(review, "append_event", pause)
    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.connect() as reader:
        first = group.create_task(attempt())
        holder = await pending
        second = group.create_task(losing_request())
        await wait_for_block(reader, holder, "transactionid", second)
        assert await reader.scalar(text("SELECT version FROM evaluations")) == 1
        assert not await reader.scalar(text("SELECT count(*) FROM evaluation_revisions"))
        assert not await reader.scalar(text("SELECT count(*) FROM events WHERE event_type='evaluation.confirmed'"))
        resume.set()
    saved, notices = first.result()
    assert saved.version == 2 and saved.weighted_total == 40 and not events
    with pytest.raises(ReportDenied, match="EVALUATION_LOCKED"):
        await attempt(version=2)
    async with engine.connect() as db:
        rev = (await db.execute(text("SELECT * FROM evaluation_revisions"))).one()
        assert rev.teacher_id == "t1" and rev.created_at == saved.confirmed_at
        assert rev.old_scores_json["scores"]["practical"] == 0 and rev.new_scores_json["weighted_total"] == 40
        assert rev.new_scores_json["weights_snapshot"] == grade["weights_snapshot"]
        rows = (await db.execute(text("""
            SELECT seq,event_type,actor_id,visibility FROM events
            WHERE event_type IN ('evaluation.teacher_reviewed','evaluation.confirmed') ORDER BY seq
        """))).all()
        assert rows == [(notices[0], "evaluation.teacher_reviewed", "t1", "student"),
                        (notices[1], "evaluation.confirmed", "t1", "student")]


@pytest.mark.parametrize("change,exc,code", [
    ("UPDATE classes SET teacher_id='t2' WHERE class_id='a'", ReportDenied, "FORBIDDEN"),
    ("UPDATE users SET status='disabled' WHERE user_id='t1'", PlatformError, "User disabled"),
    ("UPDATE class_members SET status='removed' WHERE student_id='s1'", ReportDenied, "FORBIDDEN"),
    ("UPDATE assignments SET grading_deadline=now()-interval '1 second'", ReportDenied, "EVALUATION_LOCKED"),
])
async def test_waiting_review_rechecks_after_lock(draft, attempt, change, exc, code):
    send, engine, _, confirm, _, _, _ = draft
    assert (await send("POST", confirm)).status_code == 200

    async def denied():
        with pytest.raises(exc, match=code):
            await attempt()

    async with asyncio.timeout(8), asyncio.TaskGroup() as group, engine.begin() as db:
        holder = await db.scalar(text("SELECT pg_backend_pid()"))
        await db.execute(text(change))
        pending = group.create_task(denied())
        await wait_for_block(db, holder, "transactionid", pending)
    async with engine.connect() as reader:
        assert not await reader.scalar(text("SELECT count(*) FROM evaluation_revisions"))


async def test_dynamic_deadline_and_atomic_failure(draft, attempt, monkeypatch):
    send, engine, _, confirm, _, grade, events = draft
    with pytest.raises(ReportDenied, match="REPORT_NOT_CONFIRMED"):
        await attempt()
    assert (await send("POST", confirm)).status_code == 200
    events.clear()
    async with engine.begin() as db:
        await db.execute(text("UPDATE assignments SET status='closed',due_at=now()-interval '8 days'"))
    with pytest.raises(ReportDenied, match="EVALUATION_LOCKED"):
        await attempt()
    async with engine.begin() as db:
        await db.execute(text("UPDATE system_config SET config_json='true' WHERE config_key='grading.deadline_days'"))
    with pytest.raises(ValueError):
        await attempt()
    async with engine.begin() as db:
        await db.execute(text("UPDATE system_config SET config_json='9' WHERE config_key='grading.deadline_days'"))
    append = review.append_event

    async def fail(db, event):
        if event.event_type == "evaluation.confirmed":
            raise ValueError("rollback")
        return await append(db, event)

    with monkeypatch.context() as patch:
        patch.setattr(review, "append_event", fail)
        with pytest.raises(ValueError, match="rollback"):
            await attempt()
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        assert not await db.scalar(text("SELECT count(*) FROM evaluation_revisions"))
        assert not await db.scalar(text("SELECT count(*) FROM events WHERE event_type='evaluation.teacher_reviewed'"))
    assert not events and (await attempt())[0].version == 2


@pytest.mark.parametrize("name", ["evaluation.teacher_reviewed", "evaluation.confirmed"])
@pytest.mark.parametrize("match", ["both", "aggregate", "payload", "neither"])
async def test_prior_review_event(draft, attempt, name, match):
    send, engine, _, confirm, _, grade, notices = draft
    assert (await send("POST", confirm)).status_code == 200
    notices.clear()
    eid, other = grade["evaluation_id"], "evl_" + "6" * 26
    aggregate = eid if match in ("both", "aggregate") else other
    payload = dict(evaluation_id=eid if match in ("both", "payload") else other, version=2, weighted_total=40)
    if name == "evaluation.teacher_reviewed":
        payload["revision_kind"] = "initial_review"
    async with engine.begin() as db:
        await db.execute(Event.__table__.insert().values(
            event_id="evt_" + "6" * 26, event_type=name, aggregate_type="evaluation",
            aggregate_id=aggregate, session_id=grade["session_id"], actor_id="t1",
            visibility="student", payload_json=payload,
        ))
        count = await db.scalar(text("SELECT count(*) FROM events"))
    if match == "neither":
        saved, sequences = await attempt()
        assert saved.version == 2 and len(sequences) == 2
        return
    with pytest.raises(ValueError):
        await attempt()
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        assert not await db.scalar(text("SELECT count(*) FROM evaluation_revisions"))
        assert await db.scalar(text("SELECT count(*) FROM events")) == count
        assert not notices
