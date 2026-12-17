"""Session creation transaction helpers (phase2 §2.3, R-045)."""

import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import and_, false, select, text, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import defer

from cyberlab.common.config import ConfigService
from cyberlab.common.db.repositories.system_config import snapshot
from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.users import User
from cyberlab.domain.auth.models import UserView

_LIMIT = "session.max_active_per_student"
# The two-int key space is separate from the event store's bigint lock.
_LOCK = text("""
    SELECT current_setting('transaction_isolation'),
           pg_advisory_xact_lock(hashtext('sessions.student'), hashtext(:student))
""")
_ADMISSION = text("""
    SELECT count(*) FILTER (WHERE status IN ('provisioning', 'active', 'completing')) AS active_count,
           coalesce(max(attempt_no) FILTER (WHERE assignment_id = :assignment), 0) + 1 AS next_attempt
    FROM sessions WHERE student_id = :student
""")


async def next_attempt_if_capacity(
    db: AsyncSession, config: ConfigService, student_id: str, assignment_id: str,
) -> int | None:
    """Return None at capacity. The caller owns authorization and attempt eligibility.

    Keep the same transaction through eligibility checks, insert and event append.
    Historical numbers include aborted sessions regardless of attempt consumption.
    """
    await _lock_student(db, student_id)
    return await _capacity(db, config, student_id, assignment_id)


async def _lock_student(db, student_id):
    if not db.in_transaction():
        raise RuntimeError("Session admission requires an open transaction")
    isolation = await db.scalar(_LOCK, {"student": student_id})
    if isolation != "read committed":
        raise RuntimeError("Session admission requires READ COMMITTED")


async def _capacity(db, config, student_id, assignment_id):
    # A separate statement after acquiring the lock sees the prior holder's commit.
    row = (await db.execute(_ADMISSION, {
        "student": student_id, "assignment": assignment_id,
    })).one()
    limit = config.get_int(_LIMIT)
    # The typed cache alone cannot prove provenance. Always verify this key's
    # revision chain and use the committed value if LISTEN has not caught up.
    verified = (await snapshot(db, {_LIMIT}))[_LIMIT].value
    if limit != verified:
        limit = verified
    return None if row.active_count >= limit else row.next_attempt


class AdmissionDenied(Exception):
    """Internal refusal code only; never include the request key or digest."""


@dataclass(frozen=True)
class LogAdmission:
    class_id: str
    scenario_id: str
    scenario_version: int
    dataset_id: str
    attempt_no: int


async def _lock_log_target(db, student, assignment, *, ending=False):
    if "\0" in assignment:
        raise AdmissionDenied("FORBIDDEN")
    params = {"student": student, "assignment": assignment}
    class_id = await db.scalar(text("""
        SELECT class_id FROM classes WHERE class_id =
          (SELECT class_id FROM assignments WHERE assignment_id=:assignment) FOR SHARE
    """), params)
    if class_id is None:
        raise AdmissionDenied("FORBIDDEN")
    params["class_id"] = class_id
    await db.execute(text("SELECT user_id FROM users WHERE user_id=:student FOR SHARE"), params)
    member = await db.scalar(text("""
        SELECT status FROM class_members WHERE class_id=:class_id AND student_id=:student FOR SHARE
    """), params)
    if not ending and member != "active":
        raise AdmissionDenied("FORBIDDEN")
    params["scenario"] = await db.scalar(text("""
        SELECT scenario_id FROM assignments WHERE assignment_id=:assignment FOR SHARE
    """), params)
    await db.execute(text("SELECT scenario_id FROM scenarios WHERE scenario_id=:scenario FOR SHARE"), params)
    return params


async def admit_log_session(
    db: AsyncSession, config: ConfigService, student_id: str, assignment_id: str, digest: str,
    reauthenticate: Callable[[], Awaitable[UserView]],
) -> Session | LogAdmission:
    """Admit new log sessions and authorized replays of either kind (R-049)."""
    await _lock_student(db, student_id)
    params = await _lock_log_target(db, student_id, assignment_id)
    db.expire_all()
    actor = await reauthenticate()
    if actor.user_id != student_id or actor.role != "student" or actor.status != "active":
        raise AdmissionDenied("FORBIDDEN")
    row = (await db.execute(text("""
        SELECT a.class_id, a.scenario_id, a.max_attempts, s.version, s.kind,
               s.spec_json #> '{public,dataset,dataset_id}' AS dataset_id,
               c.status='active' AND a.status='active' AND s.status='published'
                 AND (a.start_at IS NULL OR a.start_at <= statement_timestamp())
                 AND (a.due_at IS NULL OR a.due_at >= statement_timestamp()) AS available
        FROM assignments a JOIN classes c ON c.class_id=:class_id
        JOIN class_members m ON m.class_id=c.class_id AND m.student_id=:student AND m.status='active'
        JOIN scenarios s ON s.scenario_id=:scenario WHERE a.assignment_id=:assignment
    """), params)).one_or_none()
    if row is None or row.class_id != params["class_id"] or row.scenario_id != params["scenario"]:
        raise AdmissionDenied("ASSIGNMENT_MISMATCH")
    if not row.available:
        raise AdmissionDenied("SCENARIO_NOT_ASSIGNED")
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid request digest")
    existing = await db.scalar(select(Session).where(
        Session.student_id == student_id, Session.client_request_digest == digest,
    ).execution_options(populate_existing=True))
    if existing is not None:
        if existing.assignment_id != assignment_id:
            raise AdmissionDenied("IDEMPOTENCY_CONFLICT")
        if existing.class_id != row.class_id or existing.scenario_id != row.scenario_id:
            raise AdmissionDenied("ASSIGNMENT_MISMATCH")
        return existing
    if row.kind == "web_attack":
        raise AdmissionDenied("SCENARIO_UNAVAILABLE")
    if row.kind != "log_analysis":
        raise ValueError("Unknown scenario kind")
    if not isinstance(row.dataset_id, str) or not row.dataset_id.strip():
        raise ValueError("Missing log dataset identifier")
    if row.max_attempts > 3:
        raise AdmissionDenied("CONFLICT")
    # One row consumes at most one slot, even with both a completion and an end reason.
    occupied = await db.scalar(text("""
        SELECT count(*) FROM sessions WHERE student_id=:student AND assignment_id=:assignment
          AND status NOT IN ('failed','aborted')
    """), params)
    if occupied >= row.max_attempts:
        raise AdmissionDenied("ATTEMPT_CONFLICT")
    attempt = await _capacity(db, config, student_id, assignment_id)
    if attempt is None:
        raise AdmissionDenied("QUOTA_EXCEEDED")
    return LogAdmission(row.class_id, row.scenario_id, row.version, row.dataset_id, attempt)


async def visible_sessions(
    db: AsyncSession, user: UserView, *, student_id: str | None, class_id: str | None,
    assignment_id: str | None, status: str | None, start: datetime | None, end: datetime | None,
    after: tuple[datetime, str] | None, limit: int,
) -> list[Session] | None:
    """No actor row means forbidden. An authorized empty page has one null session."""
    actor = [User.user_id == user.user_id, User.status == "active", User.role == user.role]
    filters = [true()]
    if user.role != "admin":
        filters.append(select(Assignment.assignment_id).where(
            Assignment.assignment_id == Session.assignment_id, Assignment.class_id == Session.class_id,
        ).exists())
    if user.role == "student":
        student_id = user.user_id
    elif user.role == "teacher":
        taught = select(Class.class_id).where(Class.teacher_id == user.user_id)
        filters.append(Session.class_id.in_(taught))
        if class_id is not None:
            actor.append(taught.where(Class.class_id == class_id).exists())
        if assignment_id is not None:
            actor.append(select(Assignment.assignment_id).where(
                Assignment.assignment_id == assignment_id, Assignment.class_id.in_(taught),
            ).exists())
    elif user.role != "admin":
        return None

    for column, value in ((Session.student_id, student_id), (Session.class_id, class_id),
                          (Session.assignment_id, assignment_id), (Session.status, status)):
        if value is not None:
            filters.append(column == value)
    if start is not None:
        filters.append(Session.created_at >= start)
    if end is not None:
        filters.append(Session.created_at <= end)
    if after is not None:
        filters.append(tuple_(Session.created_at, Session.session_id) < after)

    # Keep the explicit teacher scope checks and page in a single statement snapshot.
    query = (
        select(Session).select_from(User).where(*actor)
        .outerjoin(Session, and_(*filters))
        .options(defer(Session.client_request_digest), defer(Session.flag_digest))
        .order_by(Session.created_at.desc(), Session.session_id.desc()).limit(limit)
    )
    rows = (await db.scalars(query)).all()
    return [row for row in rows if row is not None] if rows else None


def _session_detail_query(user: UserView, session_id: str):
    # A NUL cannot match a PostgreSQL text key. Still recheck the actor before 404.
    scope = [false() if "\0" in session_id else Session.session_id == session_id]
    if user.role != "admin":
        scope.append(select(Assignment.assignment_id).where(
            Assignment.assignment_id == Session.assignment_id,
            Assignment.class_id == Session.class_id,
            Assignment.scenario_id == Session.scenario_id,
        ).correlate(Session).exists())
        if user.role == "student":
            scope.append(Session.student_id == user.user_id)
        elif user.role == "teacher":
            scope.append(select(Class.class_id).where(
                Class.class_id == Session.class_id, Class.teacher_id == user.user_id,
            ).correlate(Session).exists())
        else:
            raise AdmissionDenied("FORBIDDEN")

    return (
        select(
            Session.session_id, Session.student_id, Session.class_id, Session.assignment_id,
            Session.scenario_id, Session.scenario_version, Session.attempt_no, Session.status,
            Session.end_reason, Session.started_at, Session.ended_at, Session.last_heartbeat_at,
            Session.created_at,
        ).select_from(User)
        .outerjoin(Session, and_(*scope))
        .where(User.user_id == user.user_id, User.role == user.role, User.status == "active",
               User.must_change_password.is_(False))
    )


async def read_session_detail(db: AsyncSession, user: UserView, session_id: str) -> dict:
    """§3.3.14: no actor row means revoked access, even for a former administrator."""
    result = await db.execute(_session_detail_query(user, session_id))
    row = result.mappings().one_or_none()
    if row is None:
        raise AdmissionDenied("FORBIDDEN")
    if row["session_id"] is None:
        raise AdmissionDenied("NOT_FOUND" if user.role == "admin" else "FORBIDDEN")
    return dict(row, score_summary=None)


async def read_log_run(db: AsyncSession, user: UserView, session_id: str):
    """Authorize against the same snapshot used to check kind and run cardinality."""
    from cyberlab.db.models.scenarios import Scenario
    from cyberlab.db.models.sim_runs import SimRun

    scope = [Session.session_id == session_id, User.user_id == user.user_id,
             User.role == user.role, User.status == "active"]
    if user.role != "admin":
        scope.extend([Assignment.class_id == Session.class_id, Assignment.scenario_id == Session.scenario_id])
        if user.role == "teacher":
            scope.append(Class.teacher_id == user.user_id)
        elif user.role == "student":
            scope.append(Session.student_id == user.user_id)
        else:
            raise AdmissionDenied("FORBIDDEN")
    query = (
        select(Session.scenario_id, Session.scenario_version, Scenario.kind, SimRun)
        .select_from(Session)
        .join(User, User.user_id == user.user_id)
        .join(Assignment, Assignment.assignment_id == Session.assignment_id)
        .join(Class, Class.class_id == Session.class_id)
        .join(Scenario, Scenario.scenario_id == Session.scenario_id)
        .outerjoin(SimRun, SimRun.session_id == Session.session_id)
        .where(*scope).limit(2)
    )
    rows = (await db.execute(query)).all()
    if not rows:
        raise AdmissionDenied("NOT_FOUND" if user.role == "admin" else "FORBIDDEN")
    scenario_id, version, kind, run = rows[0]
    if kind != "log_analysis":
        raise AdmissionDenied("SCENARIO_KIND_MISMATCH")
    if len(rows) != 1 or run is None or run.scenario_id != scenario_id:
        raise AdmissionDenied("SCENARIO_UNAVAILABLE")
    return scenario_id, version, run


async def lock_log_write(db: AsyncSession, student_id: str, session_id: str, reauthenticate, *, ending=False):
    """Serialize writes per session before locking and rechecking the admission scope."""
    target = (await db.execute(select(
        Session.assignment_id, Session.class_id, Session.scenario_id, Session.status,
    ).where(Session.session_id == session_id, Session.student_id == student_id).with_for_update())).one_or_none()
    if not target:
        raise AdmissionDenied("FORBIDDEN")
    params = await _lock_log_target(db, student_id, target.assignment_id, ending=ending)
    if target.class_id != params["class_id"] or target.scenario_id != params["scenario"]:
        raise AdmissionDenied("FORBIDDEN")
    await db.execute(text("SELECT sim_run_id FROM sim_runs WHERE session_id=:sid FOR UPDATE"), {"sid": session_id})
    db.expire_all()
    actor = await reauthenticate()
    if actor.user_id != student_id or actor.role != "student" or actor.status != "active":
        raise AdmissionDenied("FORBIDDEN")
    if ending:
        # The holder may seal the run after leaving class or losing submission rights.
        kind = await db.scalar(text("SELECT kind FROM scenarios WHERE scenario_id=:scenario"), params)
    else:
        kind = await db.scalar(text("""
            SELECT s.kind FROM assignments a
            JOIN classes c ON c.class_id=a.class_id AND c.status='active'
            JOIN class_members m ON m.class_id=c.class_id AND m.student_id=:student AND m.status='active'
            JOIN scenarios s ON s.scenario_id=a.scenario_id AND s.status='published'
            WHERE a.assignment_id=:assignment AND a.class_id=:class_id AND a.scenario_id=:scenario
              AND a.status='active' AND (a.start_at IS NULL OR a.start_at <= statement_timestamp())
              AND (a.due_at IS NULL OR a.due_at >= statement_timestamp())
        """), params)
    if kind is None:
        raise AdmissionDenied("FORBIDDEN")
    if kind != "log_analysis":
        raise AdmissionDenied("SCENARIO_KIND_MISMATCH")
    if target.status != "active":
        raise AdmissionDenied("SESSION_NOT_ACTIVE")

    if ending:
        session = await db.get(Session, session_id)
        scenario, version, run = await read_log_run(db, actor, session_id)
        dataset = await db.scalar(text("""
            SELECT spec_json #> '{public,dataset,dataset_id}'
            FROM scenarios WHERE scenario_id=:scenario AND version=:version
        """), {"scenario": scenario, "version": version})
        if (run.ended_at is not None or not isinstance(dataset, str) or not dataset
                or not isinstance(run.state_json, dict) or dataset != run.state_json.get("dataset_id")):
            raise AdmissionDenied("SCENARIO_UNAVAILABLE")
        return session, run
