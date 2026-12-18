"""Read-only historical scope for log practice evaluations (R-056)."""
from sqlalchemy import Text, cast, select, text, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.evaluations import Evaluation as E
from cyberlab.db.models.scenarios import Scenario
from cyberlab.db.models.sessions import Session as S
from cyberlab.domain.auth.models import UserView


async def begin_snapshot(db: AsyncSession) -> None:
    await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))


def _evaluation_query(*, by_session: bool):
    query = select(
        S.session_id, S.student_id, S.status.label("session_status"), Scenario.kind,
        Class.teacher_id,
        ((Assignment.class_id == S.class_id) & (Assignment.scenario_id == S.scenario_id)
         & (Scenario.version == S.scenario_version) & Class.class_id.is_not(None)
         & (E.evaluation_id.is_(None) | (E.student_id == S.student_id))).label("linked"),
        E.evaluation_id, E.status, E.version, E.created_at, E.confirmed_at, E.evaluator_teacher_id,
        E.practical_score, E.innovation_score, E.teamwork_score, E.literacy_score, E.weighted_total,
        E.process_penalty, E.comment_text, cast(E.weights_snapshot, Text).label("weights"),
        cast(E.evidence_refs, Text).label("refs"),
    )
    query = query.add_columns(S.ended_at, E.evidence_refs)
    if by_session:
        query = query.select_from(S).outerjoin(E, E.session_id == S.session_id)
    else:
        query = query.select_from(E).outerjoin(S, S.session_id == E.session_id)
    return (query.outerjoin(Assignment, Assignment.assignment_id == S.assignment_id)
            .outerjoin(Class, Class.class_id == S.class_id)
            .outerjoin(Scenario, Scenario.scenario_id == S.scenario_id))


async def read_evaluation(db: AsyncSession, user: UserView, key: str, *, by_session: bool, for_report=False):
    """Raise PermissionError for concealed targets, LookupError for visible absence."""
    admin = user.role == "admin"
    column = S.session_id if by_session else E.evaluation_id
    query = _evaluation_query(by_session=by_session).where(column == key)
    row = None if "\0" in key else (await db.execute(query)).one_or_none()
    if row is None or (row.kind is not None and row.kind != "log_analysis"):
        if admin:
            raise LookupError
        raise PermissionError
    if not row.linked:
        if admin:
            raise ValueError
        raise PermissionError
    if not (admin or user.role == "student" and row.student_id == user.user_id
            or user.role == "teacher" and row.teacher_id == user.user_id):
        raise PermissionError
    if row.evaluation_id is None and not for_report:
        raise LookupError
    return row


def _class_evaluation_keys(user: UserView, class_id: str, *, status, student_id, start, end, after, limit):
    query = _evaluation_query(by_session=False)
    filters = [
        S.class_id == class_id, S.status == "completed", Scenario.kind == "log_analysis",
        query.selected_columns.linked, E.status.in_(("auto_draft", "missing_evidence", "confirmed")),
    ]
    if user.role == "teacher":
        filters.append(Class.teacher_id == user.user_id)
    elif user.role != "admin":
        raise PermissionError
    if status is not None:
        filters.append(E.status == status)
    if student_id is not None:
        filters.append(S.student_id == student_id)
    if start is not None:
        filters.append(E.created_at >= start)
    if end is not None:
        filters.append(E.created_at <= end)
    if after is not None:
        filters.append(tuple_(E.created_at, E.evaluation_id) < after)
    return (query.with_only_columns(E.evaluation_id).where(*filters)
            .order_by(E.created_at.desc(), E.evaluation_id.desc()).limit(limit + 1))


async def list_class_evaluations(db: AsyncSession, user: UserView, class_id: str, *, limit: int, **filters):
    """§3.3.15: after class authorization, read only the page's content in the same snapshot."""
    query = _class_evaluation_keys(user, class_id, limit=limit, **filters)
    ids = (await db.scalars(query)).all()
    if not ids:
        return [], False
    page = (_evaluation_query(by_session=False).where(E.evaluation_id.in_(ids[:limit]))
            .order_by(E.created_at.desc(), E.evaluation_id.desc()))
    rows = (await db.execute(page)).all()
    if [row.evaluation_id for row in rows] != ids[:limit]:
        raise ValueError
    return rows, len(ids) > limit
