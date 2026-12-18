"""Phased session admission (phase2 §§3.3.6, 4.7)."""
import hashlib
import re
import secrets
from base64 import urlsafe_b64encode
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Query, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.errors import error_responses
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.sessions import SessionDetailView, _STORED_TIMELINE, _list_instant
from cyberlab.api.schemas.sessions import LogAnalysisSubmissionRequest, LogAnalysisSubmissionView, LogDatasetView, _instant
from cyberlab.api.schemas.sessions import EndSessionRequest, SessionStatus, SessionView, StartSessionRequest, StartSessionResponse
from cyberlab.api.v1.classes import CurrentUser, Database, Limit, _after, _page
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.sessions import AdmissionDenied, LogAdmission, admit_log_session, visible_sessions
from cyberlab.common.db.repositories.sessions import lock_log_write, read_log_run, read_session_detail
from cyberlab.common.db.repositories.tasks import log_task
from cyberlab.common.db.repositories.users import _constraint_name
from cyberlab.db.models.events import Event
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.sim_runs import SimRun
from cyberlab.domain.log_analysis import InvalidCursor, asset_for, dataset_page
from cyberlab.events import bus
from cyberlab.events.store import append_event

router = APIRouter(prefix="/sessions")

_REFUSALS = {
    "FORBIDDEN": 403, "IDEMPOTENCY_CONFLICT": 409, "ATTEMPT_CONFLICT": 409,
    "SCENARIO_NOT_ASSIGNED": 422, "ASSIGNMENT_MISMATCH": 422, "QUOTA_EXCEEDED": 429,
}


async def _create_log_run(db, student_id, assignment_id, digest, admission: LogAdmission):
    now = await db.scalar(select(func.clock_timestamp()))
    session = Session(
        session_id=ClassesRepository.new_id("ses_"), student_id=student_id, assignment_id=assignment_id,
        class_id=admission.class_id, scenario_id=admission.scenario_id, scenario_version=admission.scenario_version,
        status="active", attempt_no=admission.attempt_no, client_request_digest=digest, started_at=now,
    )
    db.add(session)
    await db.flush()
    seed = secrets.token_hex(16)
    db.add(SimRun(
        sim_run_id=ClassesRepository.new_id("sim_"), session_id=session.session_id, scenario_id=session.scenario_id,
        seed=seed, status="running", started_at=now,
        state_json=dict(dataset_id=admission.dataset_id, randomization_seed=seed, submission=None, submitted_at=None),
    ))
    await db.flush()
    event = Event(
        event_id=ClassesRepository.new_id("evt_"), event_type="session.started",
        aggregate_type="session", aggregate_id=session.session_id, session_id=session.session_id,
        actor_id=student_id, visibility="student",
        payload_json=dict(session_id=session.session_id, assignment_id=assignment_id,
                          scenario_id=session.scenario_id, scenario_kind="log_analysis", attempt_no=session.attempt_no),
    )
    return session, await append_event(db, event)


@router.post("", response_model=StartSessionResponse, status_code=202,
             responses=error_responses(400, 401, 403, 404, 409, 422, 429, 500, 503), openapi_extra={
    "parameters": [{
        "in": "header", "name": "Idempotency-Key", "required": False,
        "schema": {"type": "string", "minLength": 8, "maxLength": 64},
        "description": (
            "If supplied, send exactly once. The raw value must match the UTF-8 bytes of "
            "client_request_id without trimming or normalization. Empty, duplicate or mismatched values return 400."
        ),
    }],
})
async def start_session(body: StartSessionRequest, request: Request, user: CurrentUser,
                        db: Database, tasks: BackgroundTasks) -> StartSessionResponse:
    if user.role != "student":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    raw = body.client_request_id.encode("utf-8")
    keys = [value for name, value in request.headers.raw if name.lower() == b"idempotency-key"]
    if keys and keys != [raw]:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid idempotency header")
    digest = hashlib.sha256(raw).hexdigest()

    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    async def admit():
        try:
            return await admit_log_session(db, request.app.state.config_service, user.user_id,
                                           body.assignment_id, digest, reauthenticate)
        except AdmissionDenied as exc:
            code = exc.args[0]
            if code == "SCENARIO_UNAVAILABLE":
                raise PlatformError(503, code, "当前场景暂不可用") from None
            if code not in _REFUSALS:
                raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
            details = {"scope": "active_sessions"} if code == "QUOTA_EXCEEDED" else {}
            raise PlatformError(_REFUSALS[code], code, "Session admission denied", details) from None
        except ValueError:
            raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None

    result = await admit()
    if isinstance(result, Session):
        session = result
    else:
        try:
            session, seq = await _create_log_run(db, user.user_id, body.assignment_id, digest, result)
        except IntegrityError as exc:
            constraint = _constraint_name(exc)
            await db.rollback()
            if constraint == "ux_sessions_attempt":
                raise PlatformError(409, "ATTEMPT_CONFLICT", "Attempt conflict") from None
            if constraint != "ux_sessions_student_request":
                raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
            # A concurrent insert won. Restart authentication and authorization;
            # only a confirmed replay can succeed, never retry an insert blindly.
            await reauthenticate()
            session = await admit()
            if not isinstance(session, Session):
                raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
        else:
            tasks.add_task(bus.notify_committed, seq)
    return StartSessionResponse(
        session=SessionView.model_validate(session), sandbox=None, task=None,
        stream_url=f"/api/v1/events/stream?scope_type=session&scope_id={session.session_id}",
    )


def _session_boundary(cursor: str | None) -> tuple[datetime, str] | None:
    key = _after(cursor)
    if key is None:
        return None
    instant, session_id = key.split("|")
    if not session_id or urlsafe_b64encode(f":{key}".encode()).decode() != cursor:
        raise ValueError
    return _list_instant(instant), session_id


@router.get("", response_model=Page[SessionView], responses=error_responses(400, 401, 403))
async def list_sessions(
    user: deps.SnapshotUser, db: Database, student_id: str | None = None, class_id: str | None = None,
    assignment_id: str | None = None, status: SessionStatus | None = None,
    from_time: str | None = Query(None, alias="from"), to: str | None = None,
    limit: Limit = 20, cursor: str | None = None,
) -> Page[SessionView]:
    try:
        if user.role == "teacher" and not (student_id or "").strip():
            raise ValueError
        if user.role == "student":
            student_id = None
        if any("\0" in value for value in (student_id, class_id, assignment_id) if value is not None):
            raise ValueError
        start = _list_instant(from_time) if from_time is not None else None
        end = _list_instant(to) if to is not None else None
        if start and end and start > end:
            raise ValueError
        after = _session_boundary(cursor)
    except (ValueError, OverflowError):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    rows = await visible_sessions(
        db, user, student_id=student_id, class_id=class_id, assignment_id=assignment_id,
        status=status, start=start, end=end, after=after, limit=limit + 1,
    )
    if rows is None:
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return _page([SessionView.model_validate(row) for row in rows], limit,
                 lambda item: f"{item.created_at.isoformat()}|{item.session_id}")


@router.get("/{session_id}", response_model=SessionDetailView, responses=error_responses(401, 403, 404))
async def session_detail(session_id: str, user: deps.SnapshotUser, db: Database) -> SessionDetailView:
    try:
        row = await read_session_detail(db, user, session_id)
    except AdmissionDenied as exc:
        if exc.args == ("NOT_FOUND",) and user.role == "admin":
            raise PlatformError(404, "NOT_FOUND", "Session not found") from None
        raise PlatformError(403, "FORBIDDEN", "Forbidden") from None
    return SessionDetailView(session=SessionView.model_validate(row), sandbox=None)


def _unavailable():
    return PlatformError(503, "SCENARIO_UNAVAILABLE", "当前场景暂不可用")


def _log_state(run) -> dict:
    state = run.state_json
    if (not isinstance(state, dict) or set(state) != {"dataset_id", "randomization_seed", "submission", "submitted_at"}
            or not run.seed or state["randomization_seed"] != run.seed
            or not isinstance(state["dataset_id"], str) or not state["dataset_id"]):
        raise _unavailable()
    sub = state["submission"]
    if run.status == "running" and sub is None and state["submitted_at"] is None:
        return state
    if (run.status != "submitted" or not isinstance(sub, dict)
            or set(sub) != {"version", "submission_id", "client_seq", "items"}
            or type(sub["version"]) is not int or sub["version"] < 1
            or not isinstance(sub["submission_id"], str)
            or not re.fullmatch(r"sub_[0-7][0-9A-HJKMNP-TV-Z]{25}", sub["submission_id"])
            or not isinstance(sub["items"], dict)
            or set(sub["items"]) != {"suspicious_sources", "timeline", "remediation", "notes"}):
        raise _unavailable()
    try:
        _instant(state["submitted_at"])
        parsed = LogAnalysisSubmissionRequest.model_validate(
            {"client_seq": sub["client_seq"], **sub["items"]}, context=_STORED_TIMELINE,
        )
    except (ValueError, TypeError, OverflowError):
        raise _unavailable() from None
    # Only a larger positive sequence can advance the version by one.
    if sub["version"] > parsed.client_seq:
        raise _unavailable()
    # Compare canonical values without rewriting a historical JSON representation.
    items = parsed.model_dump(mode="json", exclude={"client_seq"})
    return dict(state, submission=dict(sub, items=items))


async def _read_log(db, user, session_id, *, reauthenticate=None, ending=False):
    try:
        if "\0" in session_id:
            raise AdmissionDenied("NOT_FOUND" if user.role == "admin" else "FORBIDDEN")
        if reauthenticate is not None:
            locked = await lock_log_write(db, user.user_id, session_id, reauthenticate, ending=ending)
            if ending:
                return locked
        return await read_log_run(db, user, session_id)
    except AdmissionDenied as exc:
        code = exc.args[0]
        if code == "SCENARIO_UNAVAILABLE":
            raise _unavailable() from None
        status = {"FORBIDDEN": 403, "NOT_FOUND": 404, "SCENARIO_KIND_MISMATCH": 422,
                  "SESSION_NOT_ACTIVE": 409}[code]
        raise PlatformError(status, code, "Log access denied") from None


@router.get("/{session_id}/log-analysis/dataset", response_model=LogDatasetView,
            responses=error_responses(400, 401, 403, 404, 422, 503))
async def get_log_dataset(session_id: str, user: deps.SnapshotUser, db: Database,
                          limit: int = Query(200, ge=1, le=500), cursor: str | None = None) -> LogDatasetView:
    scenario_id, version, run = await _read_log(db, user, session_id)
    key = (scenario_id, version, _log_state(run)["dataset_id"])
    try:
        return LogDatasetView.model_validate(dataset_page(session_id, key, run.seed, cursor, limit))
    except InvalidCursor:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    except ValueError:
        raise _unavailable() from None


def _submission_view(run, state):
    sub = state["submission"]
    if sub is None:
        raise PlatformError(404, "NOT_FOUND", "Submission not found")
    return LogAnalysisSubmissionView(
        submission_id=sub["submission_id"], session_id=run.session_id, sim_run_id=run.sim_run_id,
        dataset_id=state["dataset_id"], randomization_seed=run.seed, version=sub["version"],
        submitted_at=_instant(state["submitted_at"]), **sub["items"],
    )


@router.get("/{session_id}/log-analysis/submissions", response_model=LogAnalysisSubmissionView,
            responses=error_responses(401, 403, 404, 422, 503))
async def latest_submission(session_id: str, user: deps.SnapshotUser, db: Database) -> LogAnalysisSubmissionView:
    _, _, run = await _read_log(db, user, session_id)
    return _submission_view(run, _log_state(run))


def _is_replay(last: dict | None, client_seq: int, items: dict) -> bool:
    if last is None or client_seq > last["client_seq"]:
        return False
    if client_seq == last["client_seq"] and items == last["items"]:
        return True
    raise PlatformError(409, "IDEMPOTENCY_CONFLICT", "Submission conflict")


@router.post("/{session_id}/log-analysis/submissions", response_model=LogAnalysisSubmissionView, status_code=201,
             responses=error_responses(400, 401, 403, 409, 422, 500, 503))
async def submit_log(session_id: str, body: LogAnalysisSubmissionRequest, request: Request, user: CurrentUser,
                     db: Database, tasks: BackgroundTasks) -> LogAnalysisSubmissionView:
    if user.role != "student":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")

    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    scenario_id, version, run = await _read_log(db, user, session_id, reauthenticate=reauthenticate)
    if run.ended_at is not None:
        raise _unavailable()
    state = _log_state(run)
    last = state["submission"]
    items = body.model_dump(mode="json", exclude={"client_seq"})
    if _is_replay(last, body.client_seq, items):
        return _submission_view(run, state)
    try:
        asset_for((scenario_id, version, state["dataset_id"]))
    except ValueError:
        raise _unavailable() from None
    try:
        now = (await db.scalar(select(func.clock_timestamp()))).astimezone(timezone.utc).isoformat()
        submission = dict(version=last["version"] + 1 if last else 1, submission_id=ClassesRepository.new_id("sub_"),
                          client_seq=body.client_seq, items=items)
        run.status = "submitted"
        run.state_json = dict(state, submission=submission, submitted_at=now)
        await db.flush()
        seq = await append_event(db, Event(
            event_id=ClassesRepository.new_id("evt_"), event_type="log.submitted",
            aggregate_type="sim_run", aggregate_id=run.sim_run_id, session_id=session_id,
            actor_id=user.user_id, visibility="student",
            payload_json=dict(sim_run_id=run.sim_run_id, session_id=session_id,
                              version=submission["version"], submitted_at=now),
        ))
    except Exception:
        # Request-scoped transaction rolls back. Do not log driver errors containing JSON parameters.
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
    tasks.add_task(bus.notify_committed, seq)
    return _submission_view(run, run.state_json)


@router.post("/{session_id}/end", response_model=SessionView, status_code=202,
             responses=error_responses(400, 401, 403, 409, 422, 500, 503))
async def end_session(session_id: str, body: EndSessionRequest, request: Request, user: CurrentUser,
                      db: Database, tasks: BackgroundTasks) -> SessionView:
    if user.role != "student":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")

    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    session, run = await _read_log(db, user, session_id, reauthenticate=reauthenticate, ending=True)
    state = _log_state(run)
    try:
        asset_for((session.scenario_id, session.scenario_version, state["dataset_id"]))
    except ValueError:
        raise _unavailable() from None

    try:
        run.ended_at = await db.scalar(select(func.clock_timestamp()))
        session.status, session.end_reason = "completing", body.reason
        task = log_task(session_id, user.user_id)
        db.add(task)
        await db.flush()
        completing = await append_event(db, Event(
            event_id=ClassesRepository.new_id("evt_"), event_type="session.completing",
            aggregate_type="session", aggregate_id=session_id, session_id=session_id,
            actor_id=user.user_id, visibility="student", payload_json=dict(session_id=session_id, reason=body.reason),
        ))
        queued = await append_event(db, Event(
            event_id=ClassesRepository.new_id("evt_"), event_type="task.queued",
            aggregate_type="task", aggregate_id=task.task_id, session_id=session_id,
            actor_id=user.user_id, visibility="admin", payload_json=dict(
                task_id=task.task_id, task_kind=task.task_kind, agent_kind=task.agent_kind, priority=task.priority),
        ))
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
    tasks.add_task(bus.notify_committed, completing)
    tasks.add_task(bus.notify_committed, queued)
    return SessionView.model_validate(session)
