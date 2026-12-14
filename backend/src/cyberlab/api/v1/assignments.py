"""Teacher assignment publication and administrator edits (phase2 §3.3.6)."""
from fastapi import APIRouter, BackgroundTasks, Request

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.assignments import AssignmentCreateRequest, AssignmentPatchRequest
from cyberlab.api.schemas.classes import AssignmentView
from cyberlab.api.v1.classes import CurrentUser, Database, _reject_idempotency_key
from cyberlab.common.db.repositories.assignments import database_time, lock_resources
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.events import Event
from cyberlab.events import bus
from cyberlab.events.store import append_event

router = APIRouter()


async def _authorize(request, db, user, **target):
    creating = "class_id" in target
    if user.role != "teacher" and (creating or user.role != "admin"):
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    locked = await lock_resources(db, user.user_id, **target)
    current = await deps.get_current_user(request, await deps._bearer(request), db)
    if locked is None:
        if not creating and current.role == "admin":
            raise PlatformError(404, "NOT_FOUND", "Assignment not found")
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    group, row, published = locked
    owner = current.role == "teacher" and group.teacher_id == current.user_id
    if not owner and (creating or current.role != "admin"):
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    if creating and not published:
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    _reject_idempotency_key(request)
    if group.status == "archived" or (row is not None and row.max_attempts > 3):
        raise PlatformError(409, "CONFLICT", "Assignment unavailable")
    return row, published


def _check_window(start, due):
    if start is not None and due is not None and start >= due:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid assignment window")


async def _save(db, tasks, row, actor_id, operation, fields):
    await db.flush()
    event = Event(
        event_id=ClassesRepository.new_id("evt_"), event_type="assignment.mutation",
        aggregate_type="assignment", aggregate_id=row.assignment_id, actor_id=actor_id,
        session_id=None, visibility="admin",
        payload_json={"operation": operation, "changed_fields": sorted(fields)},
    )
    tasks.add_task(bus.notify_committed, await append_event(db, event))
    return AssignmentView.model_validate(row)


@router.post("/classes/{class_id}/assignments", response_model=AssignmentView, status_code=201)
async def create_assignment(class_id: str, body: AssignmentCreateRequest, request: Request,
                            user: CurrentUser, db: Database, tasks: BackgroundTasks) -> AssignmentView:
    await _authorize(request, db, user, class_id=class_id, scenario_id=body.scenario_id)
    _check_window(body.start_at, body.due_at)
    values = body.model_dump(exclude_none=True) | {"status": "draft"}
    row = Assignment(assignment_id=ClassesRepository.new_id("asg_"), class_id=class_id,
                     assigned_by=user.user_id, **values)
    db.add(row)
    return await _save(db, tasks, row, user.user_id, "create", values)


@router.patch("/assignments/{assignment_id}", response_model=AssignmentView)
async def patch_assignment(assignment_id: str, body: AssignmentPatchRequest, request: Request,
                           user: CurrentUser, db: Database, tasks: BackgroundTasks) -> AssignmentView:
    row, published = await _authorize(request, db, user, assignment_id=assignment_id)
    changes = {key: value for key, value in body.model_dump(exclude_unset=True).items()
               if getattr(row, key) != value}
    if not changes:
        return AssignmentView.model_validate(row)
    due = changes.get("due_at", row.due_at)
    _check_window(changes.get("start_at", row.start_at), due)
    if changes.get("status") == "active":
        if not published or (due is not None and due < await database_time(db)):
            raise PlatformError(422, "SCENARIO_NOT_ASSIGNED", "Assignment unavailable")
    for key, value in changes.items():
        setattr(row, key, value)
    return await _save(db, tasks, row, user.user_id, "patch", changes)
