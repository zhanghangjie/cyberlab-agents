"""§3.3.16: frozen report batches on a real read-only API snapshot."""
import pytest
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from test_classes import classes_api as classes_api
from test_evaluation_batch_api import EID, SID
from test_evaluation_review_read import reviewed as reviewed
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import report_ready as report_ready

from cyberlab.api.v1.reports import _view
from cyberlab.common.db.repositories.evaluation_batch import verify_report_batch
from cyberlab.common.db.repositories.evaluation_read import begin_snapshot, read_evaluation
from cyberlab.db.models.evaluations import Evaluation
from cyberlab.db.models.events import Event
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.users import User
from cyberlab.dispatcher import worker
from cyberlab.domain.auth.models import UserView


async def measure(engine, pairs, expected=None):
    async with AsyncSession(engine) as db:
        await begin_snapshot(db)
        assert await db.scalar(text("SELECT current_user")) == "cyberlab_api"
        user = UserView.model_validate(await db.get(User, "t1"))
        rows = [await read_evaluation(db, user, eid, by_session=False) for eid, _ in pairs]
        connection = (await db.connection()).sync_connection
        calls = []

        def capture(conn, cursor, statement, params, context, many):
            calls.append(statement.lstrip().split()[0].upper())

        event.listen(connection, "before_cursor_execute", capture)
        try:
            reports = await verify_report_batch(db, user, rows, [rid for _, rid in pairs])
        finally:
            event.remove(connection, "before_cursor_execute", capture)
            assert len(calls) <= 4 and all(op == "SELECT" for op in calls)
            assert bool(calls) == bool(rows)
        assert expected is not None and calls == ["SELECT"] * expected
        return [_view(report).model_dump(mode="json") for report in reports]


@pytest.fixture
async def mixed(reviewed, report_ready):
    send, engine, _, path, card, grade, *_, notices = reviewed
    async with engine.begin() as db:
        session = (await db.execute(select(Session.__table__))).mappings().one()
        await db.execute(Session.__table__.insert().values(
            dict(session, session_id=SID, attempt_no=2, client_request_digest=None)))
        await db.execute(Evaluation.__table__.insert().values(dict(grade, session_id=SID, evaluation_id=EID)))
    other = f"/api/v1/sessions/{SID}/report"
    queued = await send("POST", other + "s", "t1", json={})
    assert queued.status_code == 202
    assert await worker.run_once(report_ready[4])
    rid = queued.json()["report_id"]
    assert (await send("POST", f"/api/v1/reports/{rid}/confirm")).status_code == 200
    notices.clear()
    return [(EID, rid), (grade["evaluation_id"], card["report_id"])], [other, path]


@pytest.mark.parametrize("report_ready", [True, False], indirect=True)
async def test_mixed_snapshot_and_original_content(reviewed, mixed):
    send, engine, *_, notices = reviewed
    pairs, paths = mixed
    replies = [await send("GET", path, "t1") for path in paths]
    assert all(reply.status_code == 200 for reply in replies)
    details = [reply.json() for reply in replies]
    assert await measure(engine, [], 0) == []
    assert await measure(engine, pairs[:1], 3) == details[:1]
    assert await measure(engine, pairs[1:], 4) == details[1:]
    assert await measure(engine, pairs, 4) == details
    assert await measure(engine, pairs[::-1], 4) == details[::-1]
    with pytest.raises(ValueError):
        await measure(engine, [(pairs[0][0], pairs[1][1]), (pairs[1][0], pairs[0][1])])
    assert not notices


@pytest.mark.parametrize("damage", ["actor", "absent", "task", "draft"])
async def test_unreviewed_requires_owner_confirmation(draft, damage):
    _, engine, _, _, card, grade, _ = draft
    rid, sid = card["report_id"], grade["session_id"]
    async with engine.begin() as db:
        if damage != "draft":
            await db.execute(text("UPDATE reports SET status='student_confirmed'"))
        if damage != "absent":
            await db.execute(Event.__table__.insert().values(
                event_id="evt_" + "6" * 26, event_type="report.student_confirmed", aggregate_type="report",
                aggregate_id=rid, session_id=sid, actor_id="s2" if damage == "actor" else "s1",
                visibility="teacher", payload_json={"report_id": rid, "version": 1},
            ))
        if damage == "task":
            await db.execute(text("UPDATE agent_tasks SET output_json=NULL WHERE task_kind='report_draft'"))
    with pytest.raises(ValueError):
        await measure(engine, [(grade["evaluation_id"], rid)])


@pytest.mark.parametrize("reviewed", ["old", "duplicate", "no_event", "report"], indirect=True)
async def test_mixed_rejects_corrupt_review(reviewed, mixed):
    with pytest.raises(ValueError):
        await measure(reviewed[1], mixed[0])
