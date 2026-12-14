"""Explicit generation requests for evidence-only log reports (R-057)."""
from fastapi import APIRouter, BackgroundTasks, Request

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.reports import ReportGenerateRequest, ReportTaskResponse
from cyberlab.api.schemas.sessions import AgentTaskView
from cyberlab.api.v1.classes import CurrentUser, Database
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.reports import ReportDenied, lock_report_scope, request_report
from cyberlab.db.models.events import Event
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


@router.post("/sessions/{session_id}/reports", response_model=ReportTaskResponse, status_code=202)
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
