"""§3.3.16: authorized report history under the caller's read-only snapshot."""
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.evaluations import Evaluation
from cyberlab.db.models.reports import Report
from cyberlab.db.models.scenarios import Scenario
from cyberlab.db.models.sessions import Session
from cyberlab.domain.auth.models import UserView

from .evaluation_batch import _index, verify_report_batch
from .evaluation_read import _evaluation_query


def _session_scope(user: UserView):
    """Historical access is independent of completion, evaluations and reports."""
    query = (select(Session.session_id).select_from(Session)
             .join(Class, Class.class_id == Session.class_id)
             .join(Assignment, Assignment.assignment_id == Session.assignment_id)
             .join(Scenario, Scenario.scenario_id == Session.scenario_id)
             .where(Assignment.class_id == Session.class_id, Assignment.scenario_id == Session.scenario_id,
                    Scenario.version == Session.scenario_version, Scenario.kind == "log_analysis"))
    if user.role == "teacher":
        return query.where(Class.teacher_id == user.user_id)
    if user.role != "admin":
        raise PermissionError
    return query


def _report_keys(user, *, class_id, session_id, student_id, status, start, end, after, limit):
    query = (_session_scope(user)
             .join(Evaluation, Evaluation.session_id == Session.session_id)
             .join(Report, Report.session_id == Session.session_id)
             .where(Session.status == "completed", Report.status == "student_confirmed",
                    Evaluation.student_id == Session.student_id, Report.student_id == Session.student_id,
                    Report.evaluation_id == Evaluation.evaluation_id)
             .with_only_columns(Report.report_id, Evaluation.evaluation_id))
    for column, value in ((Session.class_id, class_id), (Session.session_id, session_id),
                          (Session.student_id, student_id), (Report.status, status)):
        if value is not None:
            query = query.where(column == value)
    if start is not None:
        query = query.where(Report.created_at >= start)
    if end is not None:
        query = query.where(Report.created_at <= end)
    if after is not None:
        query = query.where(tuple_(Report.created_at, Report.report_id) < after)
    return query.order_by(Report.created_at.desc(), Report.report_id.desc()).limit(limit + 1)


async def list_reports(db: AsyncSession, user: UserView, *, class_id, session_id, limit, **filters):
    if user.role == "teacher":
        if class_id is not None:
            owned = select(Class.class_id).where(Class.class_id == class_id, Class.teacher_id == user.user_id)
            if await db.scalar(owned) is None:
                raise PermissionError
        if session_id is not None:
            visible = _session_scope(user).where(Session.session_id == session_id)
            if await db.scalar(visible) is None:
                raise PermissionError
    query = _report_keys(user, class_id=class_id, session_id=session_id, limit=limit, **filters)
    keys = (await db.execute(query)).all()
    if not keys:
        return [], False
    page = keys[:limit]
    ids = [k.evaluation_id for k in page]
    rows = _evaluation_query(by_session=False).where(Evaluation.evaluation_id.in_(ids))
    indexed = _index((await db.execute(rows)).all(), "evaluation_id", ids)
    reports = await verify_report_batch(db, user, [indexed[eid] for eid in ids], [k.report_id for k in page])
    return reports, len(keys) > limit
