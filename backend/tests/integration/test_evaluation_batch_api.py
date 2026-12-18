"""§3.3.15 count only batch SQL on the actual API connection in a read-only snapshot."""
import pytest
from sqlalchemy import event, select, text
from sqlalchemy.ext.asyncio import AsyncSession
from test_classes import classes_api as classes_api
from test_evaluation_review_read import reviewed as reviewed
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import report_ready as report_ready

from cyberlab.api.v1.evaluations import _view
from cyberlab.common.db.repositories.evaluation_batch import verify_review_batch
from cyberlab.common.db.repositories.evaluation_read import begin_snapshot, read_evaluation
from cyberlab.common.db.repositories.reports import ReportDenied
from cyberlab.db.models.agent_tasks import AgentTask
from cyberlab.db.models.evaluation_revisions import EvaluationRevision
from cyberlab.db.models.evaluations import Evaluation
from cyberlab.db.models.events import Event
from cyberlab.db.models.reports import Report
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.users import User
from cyberlab.domain.auth.models import UserView

SUFFIX = "5" * 26
SID, EID, RID = "ses_" + SUFFIX, "evl_" + SUFFIX, "rpt_" + SUFFIX


async def confirmation(db, aggregate, payload, suffix=SUFFIX):
    await db.execute(Event.__table__.insert().values(
        event_id="evt_" + suffix, event_type="report.student_confirmed", aggregate_type="report",
        aggregate_id=aggregate, session_id=SID, actor_id="s1", visibility="teacher",
        payload_json={"report_id": payload, "version": 1},
    ))


async def second_review(engine, grade):
    """Independent session with the same end time, scores and frozen report template."""
    async with engine.begin() as db:
        async def copy(model, **changes):
            table = model.__table__
            source = (await db.execute(select(table))).mappings().one()
            await db.execute(table.insert().values(dict(source, **changes)))

        await copy(Session, session_id=SID, attempt_no=2, client_request_digest=None)
        await copy(Evaluation, evaluation_id=EID, session_id=SID)
        await copy(EvaluationRevision, evaluation_id=EID, revision_id="rev_" + SUFFIX)
        await copy(Report, report_id=RID, session_id=SID, evaluation_id=EID)
        await db.execute(AgentTask.__table__.insert().values(
            task_id="tsk_" + SUFFIX, session_id=SID, requester_id=grade["student_id"],
            agent_kind="reporter", task_kind="report_draft", status="succeeded",
            priority=5, max_attempts=2, timeout_seconds=30, idempotency_key="log-report:" + SID,
            input_json=dict(session_id=SID, evaluation_id=EID, report_id=RID, report_version=1),
            output_json={"report_id": RID},
        ))
        await confirmation(db, RID, RID)


async def measure(engine, ids):
    async with AsyncSession(engine) as db:
        await begin_snapshot(db)
        assert await db.scalar(text("SELECT current_user")) == "cyberlab_api"
        user = UserView.model_validate(await db.get(User, "t1"))
        rows = [await read_evaluation(db, user, eid, by_session=False) for eid in ids]
        connection = (await db.connection()).sync_connection
        calls = []

        def capture(conn, cursor, statement, params, context, many):
            calls.append(statement.lstrip().split()[0].upper())

        event.listen(connection, "before_cursor_execute", capture)
        try:
            await verify_review_batch(db, user, rows)
        finally:
            event.remove(connection, "before_cursor_execute", capture)
            assert len(calls) <= 4 and all(op == "SELECT" for op in calls)
            assert bool(calls) == bool(ids)
        assert calls == ["SELECT"] * (4 if ids else 0)
        return [_view(r, r.evidence_refs, r.evidence_refs["missing_items"]).model_dump(mode="json") for r in rows]


@pytest.mark.parametrize("report_ready", [False, True], indirect=True)
async def test_batch_count_and_detail_equivalence(reviewed):
    send, engine, _, _, _, grade, *_, notices = reviewed
    await second_review(engine, grade)
    assert await measure(engine, []) == []
    for ids in ([grade["evaluation_id"]], [EID, grade["evaluation_id"]]):
        results = await measure(engine, ids)
        for eid, item in zip(ids, results, strict=True):
            response = await send("GET", "/api/v1/evaluations/" + eid, "t1")
            assert response.status_code == 200 and response.json() == item
    assert not notices


@pytest.mark.parametrize("reviewed", ["old", "duplicate", "absent", "report", "binding", "missing_report",
                                     "no_event", "type", "extra", "teacher", "weight",
                                     "total", "template", "penalty"], indirect=True)
async def test_batch_rejects_invalid_history(reviewed):
    _, engine, _, _, _, grade, *_ = reviewed
    with pytest.raises((ValueError, ReportDenied)):
        await measure(engine, [grade["evaluation_id"]])


@pytest.mark.parametrize("conflict", ["payload_only", "aggregate_only", "cross", "task", "duplicate_report"])
async def test_reject_conflicting_evidence_in_mixed_page(reviewed, conflict):
    _, engine, _, _, card, grade, *_ = reviewed
    aggregate = "unrelated" if conflict == "payload_only" else RID
    payload = {"aggregate_only": "unrelated", "cross": card["report_id"]}.get(conflict, RID)
    await second_review(engine, grade)
    async with engine.begin() as db:
        if conflict in ("payload_only", "aggregate_only", "cross"):
            await confirmation(db, aggregate, payload, "6" * 26)
        elif conflict == "task":
            await db.execute(text("UPDATE agent_tasks SET output_json=NULL WHERE session_id=:s"), {"s": SID})
        elif conflict == "duplicate_report":
            await db.execute(text("""
                INSERT INTO reports(report_id,session_id,evaluation_id,student_id,version,status)
                VALUES ('other',:s,:e,'s1',2,'student_confirmed')
            """), {"s": SID, "e": EID})
    with pytest.raises((ValueError, ReportDenied)):
        await measure(engine, [grade["evaluation_id"], EID])
