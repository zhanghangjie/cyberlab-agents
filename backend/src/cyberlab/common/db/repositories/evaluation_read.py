"""Read-only historical scope for log practice evaluations (R-056)."""
from sqlalchemy import Text, cast, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.evaluations import Evaluation as E
from cyberlab.db.models.scenarios import Scenario
from cyberlab.db.models.sessions import Session as S
from cyberlab.domain.auth.models import UserView


async def begin_snapshot(db: AsyncSession) -> None:
    await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"))


async def read_evaluation(db: AsyncSession, user: UserView, key: str, *, by_session: bool, for_report=False):
    """Raise PermissionError for concealed targets, LookupError for visible absence."""
    admin = user.role == "admin"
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
    if for_report:
        query = query.add_columns(S.ended_at, E.evidence_refs)
    if by_session:
        query = query.select_from(S).outerjoin(E, E.session_id == S.session_id).where(S.session_id == key)
    else:
        query = query.select_from(E).outerjoin(S, S.session_id == E.session_id).where(E.evaluation_id == key)
    query = (query.outerjoin(Assignment, Assignment.assignment_id == S.assignment_id)
             .outerjoin(Class, Class.class_id == S.class_id)
             .outerjoin(Scenario, Scenario.scenario_id == S.scenario_id))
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
