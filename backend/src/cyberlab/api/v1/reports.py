"""Evidence-only log reports and confirmed history (§3.3.11–12, §3.3.16)."""
from base64 import urlsafe_b64encode
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.errors import error_responses
from cyberlab.api.schemas.reports import ReportGenerateRequest, ReportTaskResponse, ReportView
from cyberlab.api.schemas.sessions import AgentTaskView, _list_instant
from cyberlab.api.v1.classes import CurrentUser, Database, Limit, _after
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.reports import ReportDenied, lock_report_scope, request_report
from cyberlab.common.db.repositories.evaluation_review import verify_new_confirmation, verify_review
from cyberlab.common.db.repositories.report_read import list_reports
from cyberlab.common.db.repositories.reports import report_for_user, verify_report
from cyberlab.db.models.events import Event
from cyberlab.domain.auth.models import UserView
from cyberlab.events import bus
from cyberlab.events.store import append_event

router = APIRouter()
_ERRORS = {"FORBIDDEN": 403, "NOT_FOUND": 404, "CONFLICT": 409,
           "REPORT_LOCKED": 409, "IDEMPOTENCY_CONFLICT": 409}


def _task_response(task, rid):
    if task.error_code not in (None, "INTERNAL_ERROR", "AGENT_TIMEOUT"):
        raise ValueError
    return ReportTaskResponse(report_id=rid, task=AgentTaskView(
        task_id=task.task_id, status=task.status, attempts=task.attempts,
        started_at=task.started_at, finished_at=None if task.status == "queued" else task.finished_at,
        result={"report_id": rid} if task.status == "succeeded" else None,
        error_code=task.error_code,
    ))


@router.post("/sessions/{session_id}/reports", response_model=ReportTaskResponse, status_code=202,
             responses=error_responses(400, 401, 403, 404, 409, 500), openapi_extra={
    "parameters": [{
        "in": "header", "name": "Idempotency-Key", "required": False,
        "schema": {"type": "string", "minLength": 1},
        "description": (
            "If supplied, send exactly once. The raw value must match log-report:{session_id} byte for byte. "
            "Empty, duplicate or mismatched values return 400."
        ),
    }],
})
async def generate_report(session_id: str, body: ReportGenerateRequest, request: Request,
                          user: CurrentUser, db: Database, tasks: BackgroundTasks) -> ReportTaskResponse:
    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    try:
        row = await lock_report_scope(db, session_id, user, reauthenticate)
        keys = [value for name, value in request.scope["headers"] if name.lower() == b"idempotency-key"]
        if body.student_notes is not None or (keys and keys != [("log-report:" + session_id).encode()]):
            raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters")
        task, rid, created = await request_report(db, session_id, user.user_id, row)
        if created:
            seq = await append_event(db, Event(
                event_id=ClassesRepository.new_id("evt_"), event_type="task.queued",
                aggregate_type="task", aggregate_id=task.task_id, session_id=session_id,
                actor_id=user.user_id, visibility="admin", payload_json=dict(
                    task_id=task.task_id, agent_kind=task.agent_kind,
                    task_kind=task.task_kind, priority=task.priority),
            ))
            tasks.add_task(bus.notify_committed, seq)
        return _task_response(task, rid)
    except ReportDenied as error:
        code = error.args[0]
        raise PlatformError(_ERRORS[code], code, "Report request denied") from None
    except PlatformError:
        raise
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None


def _view(report):
    return ReportView(
        report_id=report.report_id, session_id=report.session_id, evaluation_id=report.evaluation_id,
        student_id=report.student_id, version=report.version, report_status=report.status,
        markdown_text=report.markdown_text, student_notes=report.student_notes,
        teacher_comment=report.teacher_comment, archived_at=report.archived_at, created_at=report.created_at,
        sections=report.sections_json["sections"], missing_evidence=report.sections_json["missing_evidence"],
        degraded=report.sections_json["degraded"],
    )


@router.get("/sessions/{session_id}/report", response_model=ReportView,
            responses=error_responses(401, 403, 404, 500))
async def get_report(session_id: str, user: deps.SnapshotUser, db: Database) -> ReportView:
    try:
        row, report = await report_for_user(db, user, sid=session_id)
        if row.version == 2:
            await verify_review(db, row, report)
        else:
            await verify_report(db, row, report)
        return _view(report)
    except ReportDenied as error:
        code = error.args[0]
        raise PlatformError(_ERRORS[code], code, "Report request denied") from None
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None


async def _report_reader(user: deps.SnapshotUser) -> UserView:
    if user.role not in ("teacher", "admin"):
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return user


def _report_boundary(cursor):
    key = _after(cursor)
    if key is None:
        return None
    instant, report_id = key.split("|")
    if not report_id or urlsafe_b64encode(f":{key}".encode()).decode() != cursor:
        raise ValueError
    return _list_instant(instant), report_id


@router.get("/reports", response_model=Page[ReportView],
            responses=error_responses(400, 401, 403, 500))
async def confirmed_reports(
    user: Annotated[UserView, Depends(_report_reader)], db: Database,
    class_id: str | None = None, student_id: str | None = None, session_id: str | None = None,
    status: Literal["draft", "student_confirmed", "teacher_reviewed", "archived"] | None = None,
    from_time: str | None = Query(None, alias="from"), to: str | None = None,
    limit: Limit = 20, cursor: str | None = None,
) -> Page[ReportView]:
    try:
        for value in (class_id, student_id, session_id):
            if value is not None and (not value.strip() or "\0" in value):
                raise ValueError
        start = _list_instant(from_time) if from_time is not None else None
        end = _list_instant(to) if to is not None else None
        if start and end and start > end:
            raise ValueError
        after = _report_boundary(cursor)
    except (ValueError, OverflowError):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    try:
        reports, more = await list_reports(
            db, user, class_id=class_id, student_id=student_id, session_id=session_id,
            status=status, start=start, end=end, after=after, limit=limit,
        )
        items = [_view(report) for report in reports]
        boundary = None
        if more:
            last = items[-1]
            key = f":{last.created_at.isoformat()}|{last.report_id}"
            boundary = urlsafe_b64encode(key.encode()).decode()
        return Page[ReportView](items=items, next_cursor=boundary)
    except PermissionError:
        raise PlatformError(403, "FORBIDDEN", "Forbidden") from None
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None


async def _has_body(request: Request) -> bool:
    async for chunk in request.stream():
        if chunk:
            return True
    return False


@router.post("/reports/{report_id}/confirm", response_model=ReportView,
             responses=error_responses(400, 401, 403, 409, 500), openapi_extra={
    "parameters": [{
        "in": "header", "name": "Idempotency-Key", "required": False,
        "schema": {"type": "string", "minLength": 1},
        "description": (
            "If supplied, send exactly once. The raw value must match report-confirm:{report_id} byte for byte. "
            "Empty, duplicate or mismatched values return 400."
        ),
    }],
})
async def confirm_report(report_id: str, request: Request, user: CurrentUser,
                         db: Database, tasks: BackgroundTasks) -> ReportView:
    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    try:
        nonempty = await _has_body(request)
        row, report = await report_for_user(db, user, rid=report_id, reauthenticate=reauthenticate)
        keys = [value for name, value in request.scope["headers"] if name.lower() == b"idempotency-key"]
        if nonempty or (keys and keys != [("report-confirm:" + report_id).encode()]):
            raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters")
        if report.status == "student_confirmed":
            raise ReportDenied("REPORT_LOCKED")
        await verify_new_confirmation(db, row, report)
        report.status = "student_confirmed"
        await db.flush()
        seq = await append_event(db, Event(
            event_id=ClassesRepository.new_id("evt_"), event_type="report.student_confirmed",
            aggregate_type="report", aggregate_id=report_id, session_id=report.session_id,
            actor_id=user.user_id, visibility="teacher", payload_json=dict(report_id=report_id, version=1),
        ))
        tasks.add_task(bus.notify_committed, seq)
        return _view(report)
    except ReportDenied as error:
        code = error.args[0]
        raise PlatformError(_ERRORS[code], code, "Report request denied") from None
    except PlatformError:
        raise
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
