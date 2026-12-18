"""§3.3.15–16: verify authorized page rows in the caller's read snapshot."""

from sqlalchemy import Text, cast, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.agent_tasks import AgentTask
from cyberlab.db.models.evaluation_revisions import EvaluationRevision as Revision
from cyberlab.db.models.events import Event
from cyberlab.db.models.reports import Report
from cyberlab.domain.auth.models import UserView

from .evaluation_review import (
    check_confirmation_events, check_confirmation_status, check_review_header, check_review_revisions,
)
from .reports import check_report_content, check_report_links, report_task_id


def _index(records, key, expected):
    """Reject duplicate, missing and foreign keys before using any related row."""
    if len(records) != len(expected) or len(set(expected)) != len(expected):
        raise ValueError
    indexed = {}
    for record in records:
        value = getattr(record, key)
        if value in indexed:
            raise ValueError
        indexed[value] = record
    if indexed.keys() != set(expected):
        raise ValueError
    return indexed


def _revision_query(ids):
    return select(
        Revision.evaluation_id, Revision.revision_id, Revision.teacher_id, Revision.created_at,
        Revision.revision_kind, Revision.reason, cast(Revision.old_scores_json, Text).label("prior"),
        cast(Revision.new_scores_json, Text).label("final"),
    ).where(Revision.evaluation_id.in_(ids)).limit(len(ids) + 1)


def _event_query(ids):
    # Use one OR so a valid dual match counts once and a mismatched alias is never hidden.
    return select(
        Event.aggregate_type, Event.aggregate_id, Event.session_id, Event.actor_id,
        Event.visibility, Event.payload_json,
    ).where(
        Event.event_type == "report.student_confirmed",
        or_(Event.aggregate_id.in_(ids), Event.payload_json["report_id"].astext.in_(ids)),
    ).limit(len(ids) + 1)


async def verify_review_batch(db: AsyncSession, user: UserView, rows) -> None:
    """The evaluation list supplies v2 rows only."""
    await _verify(db, user, rows, review_only=True)


async def verify_report_batch(db: AsyncSession, user: UserView, rows, report_ids: list[str]) -> list[Report]:
    """Match authorized evaluation rows to the exact report keys in page order."""
    if len(rows) != len(report_ids) or len(set(report_ids)) != len(report_ids):
        raise ValueError
    reports = await _verify(db, user, rows, review_only=False)
    if [report.report_id for report in reports] != report_ids:
        raise ValueError
    return reports


def _review_ids(rows, *, review_only):
    ids = []
    for row in rows:
        if type(row.version) is not int:
            raise ValueError
        if not review_only and row.version == 1:
            continue
        check_review_header(row)
        ids.append(row.evaluation_id)
    if len({r.evaluation_id for r in rows}) != len(rows):
        raise ValueError
    return ids


async def _verify(db, user, rows, *, review_only) -> list[Report]:
    if not rows:
        return []
    ids = _review_ids(rows, review_only=review_only)
    sessions = [r.session_id for r in rows]
    report_query = select(Report).where(Report.session_id.in_(sessions)).limit(len(rows) + 1)
    reports = _index((await db.scalars(report_query)).all(), "session_id", sessions)
    revisions = {}
    if ids:
        revisions = _index((await db.execute(_revision_query(ids))).all(), "evaluation_id", ids)

    checks = []
    for row in rows:
        report = check_report_links(user, row, [reports[row.session_id]])
        before = row if row.version == 1 else check_review_revisions(row, [revisions[row.evaluation_id]])
        check_confirmation_status(report)
        checks.append((before, report, report_task_id(before, report)))

    task_ids = [task_id for _, _, task_id in checks]
    report_ids = [report.report_id for _, report, _ in checks]
    task_query = select(AgentTask).where(AgentTask.task_id.in_(task_ids)).limit(len(rows) + 1)
    tasks = _index((await db.scalars(task_query)).all(), "task_id", task_ids)
    events = _index((await db.execute(_event_query(report_ids))).all(), "aggregate_id", report_ids)
    for before, report, task_id in checks:
        # check_report_content validates the original automatic evaluation via report_evidence.
        check_report_content(before, report, tasks[task_id])
        check_confirmation_events(report, [events[report.report_id]])
    return [report for _, report, _ in checks]
