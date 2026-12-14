"""Class and member API (phase2 §3.3.2)."""

from base64 import b64decode, urlsafe_b64encode
from collections import Counter
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.datastructures import UploadFile
from starlette.exceptions import HTTPException

from cyberlab.api import deps
from cyberlab.api.deps import get_current_user, get_db_session
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import (
    AssignmentStatus,
    AssignmentView,
    ClassCreateRequest,
    ClassMemberView,
    ClassPatchRequest,
    ClassStatus,
    ClassView,
    MemberAddRequest,
    MemberImportResponse,
    MemberImportRowResult,
    MemberStatus,
    Page,
)
from cyberlab.api.schemas.weights import WeightConfigUpsert, WeightConfigView
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.common.db.repositories.weight_configs import WeightConfigsRepository
from cyberlab.db.models.classes import Class
from cyberlab.db.models.events import Event
from cyberlab.domain.auth.models import UserView
from cyberlab.domain.classes.csv_import import InvalidCSV, import_students, parse_csv
from cyberlab.events import bus
from cyberlab.events.store import append_event

router = APIRouter(prefix="/classes")
CurrentUser = Annotated[UserView, Depends(get_current_user)]
Database = Annotated[AsyncSession, Depends(get_db_session, scope="function")]
Limit = Annotated[int, Query(ge=1, le=100)]


def _after(cursor: str | None) -> str | None:
    if cursor is None:
        return None
    try:
        key = b64decode(cursor, altchars=b"-_", validate=True).decode()
        if key.startswith(":") and "\0" not in key:
            return key[1:]
    except ValueError:
        pass
    raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters", {"field": "cursor"})


def _page[T](items: list[T], limit: int, key: Callable[[T], str]) -> Page[T]:
    cursor = urlsafe_b64encode(f":{key(items[limit - 1])}".encode()).decode() if len(items) > limit else None
    return Page(items=items[:limit], next_cursor=cursor)


async def _class(repo: ClassesRepository, user: UserView, class_id: str, *,
                 staff_only: bool = False, for_update: bool = False) -> Class:
    row = None
    if not staff_only or user.role in {"teacher", "admin"}:
        row = await repo.get(user.user_id, user.role, class_id, for_update=for_update)
    if row is not None:
        return row
    if user.role == "admin":
        raise PlatformError(404, "NOT_FOUND", "Class not found")
    raise PlatformError(403, "FORBIDDEN", "Forbidden")


@router.get("", response_model=Page[ClassView])
async def list_classes(user: CurrentUser, db: Database, status: ClassStatus | None = None,
                       role_view: Literal["teacher", "student"] | None = None,
                       limit: Limit = 20, cursor: str | None = None) -> Page[ClassView]:
    if role_view is not None and role_view != user.role:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters", {"field": "role_view"})
    rows = await ClassesRepository(db).list(user.user_id, user.role, status, _after(cursor), limit + 1)
    return _page([ClassView.model_validate(row) for row in rows], limit, lambda item: item.class_id)


def _reject_idempotency_key(request: Request) -> None:
    if any(name.lower() == b"idempotency-key" for name, _ in request.headers.raw):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters", {"field": "Idempotency-Key"})


async def _class_creator(request: Request, user: CurrentUser, db: Database) -> str:
    if user.role != "teacher":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    await UsersRepository(db).lock_users(user.user_id)
    user = await get_current_user(request, await deps._bearer(request), db)
    if user.role != "teacher":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    _reject_idempotency_key(request)
    return user.user_id


@router.post("", response_model=ClassView, status_code=201)
async def create_class(body: ClassCreateRequest, teacher_id: Annotated[str, Depends(_class_creator)],
                       db: Database) -> ClassView:
    row = await ClassesRepository(db).create(teacher_id, body.name, body.term)
    return ClassView.model_validate(row)


async def _class_for_patch(class_id: str, request: Request, user: CurrentUser, db: Database) -> Class:
    row = await _class(ClassesRepository(db), user, class_id, staff_only=True, for_update=True)
    _reject_idempotency_key(request)
    if request.method != "PATCH" and row.status == "archived":
        raise PlatformError(409, "CONFLICT", "Class archived")
    return row


async def _audit(db: Database, tasks: BackgroundTasks, user: UserView, row: Class, operation: str, ids: list[str]):
    if user.role == "admin":
        event = Event(event_id=ClassesRepository.new_id("evt_"), event_type="class.admin_mutation",
                      actor_id=user.user_id, aggregate_type="class", aggregate_id=row.class_id,
                      visibility="admin", session_id=None,
                      payload_json={"operation": operation, "changed": True, "student_ids": ids})
        # Function-scoped database dependencies commit before response background tasks.
        tasks.add_task(bus.notify_committed, await append_event(db, event))


@router.patch("/{class_id}", response_model=ClassView)
async def patch_class(request: Request, body: ClassPatchRequest, row: Annotated[Class, Depends(_class_for_patch)],
                      db: Database, user: CurrentUser, tasks: BackgroundTasks) -> ClassView:
    changes = body.model_dump(exclude_unset=True)
    if row.status == "archived" and changes.get("status") == "active":
        locked = await UsersRepository(db).lock_users(user.user_id, row.teacher_id)
        user = await get_current_user(request, await deps._bearer(request), db)
        if user.role != "admin" and not (user.role == "teacher" and row.teacher_id == user.user_id):
            raise PlatformError(403, "FORBIDDEN", "Forbidden")
        if locked[row.teacher_id].role != "teacher":
            raise PlatformError(409, "CONFLICT", "Class owner is no longer a teacher")
    if any(getattr(row, key) != value for key, value in changes.items()):
        row = await ClassesRepository(db).patch(row, changes)
        await _audit(db, tasks, user, row, "class_patch", [])
    return ClassView.model_validate(row)


@router.get("/{class_id}", response_model=ClassView)
async def get_class(class_id: str, user: CurrentUser, db: Database) -> ClassView:
    return ClassView.model_validate(await _class(ClassesRepository(db), user, class_id))


@router.get("/{class_id}/assignments", response_model=Page[AssignmentView])
async def list_assignments(
    class_id: str, user: CurrentUser, db: Database, status: AssignmentStatus | None = None,
    scenario_id: str | None = None, limit: Limit = 20, cursor: str | None = None,
) -> Page[AssignmentView]:
    repo = ClassesRepository(db)
    read = {"teacher": repo.teacher_assignments, "student": repo.student_assignments}.get(user.role)
    if read is None:
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    rows = await read(user.user_id, class_id, status=status, scenario_id=scenario_id,
                      after=_after(cursor), limit=limit + 1)
    if rows is None:
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return _page([AssignmentView.model_validate(row) for row in rows], limit, lambda item: item.assignment_id)


@router.get("/{class_id}/members", response_model=Page[ClassMemberView])
async def list_members(class_id: str, user: CurrentUser, db: Database, status: MemberStatus = "active",
                       q: str | None = None, limit: Limit = 20, cursor: str | None = None) -> Page[ClassMemberView]:
    repo = ClassesRepository(db)
    await _class(repo, user, class_id, staff_only=True)
    rows = await repo.members(class_id, status, q, _after(cursor), limit + 1)
    return _page([ClassMemberView.model_validate(row) for row in rows], limit, lambda item: item.student_id)


@router.post("/{class_id}/members", response_model=list[ClassMemberView])
async def add_members(body: MemberAddRequest, row: Annotated[Class, Depends(_class_for_patch)],
                      db: Database, user: CurrentUser, tasks: BackgroundTasks) -> list[ClassMemberView]:
    members = await ClassesRepository(db).add_members(row.class_id, body.student_ids)
    if members is None:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters", {"field": "student_ids"})
    changed, members = members
    if changed:
        await _audit(db, tasks, user, row, "members_add", changed)
    return [ClassMemberView.model_validate(member) for member in members]


@router.delete("/{class_id}/members/{student_id}", response_model=None, status_code=204)
async def remove_member(student_id: str, row: Annotated[Class, Depends(_class_for_patch)],
                        db: Database, user: CurrentUser, tasks: BackgroundTasks) -> None:
    changed = await ClassesRepository(db).remove_member(row.class_id, student_id)
    if changed is None:
        raise PlatformError(404, "NOT_FOUND", "Member not found")
    if changed:
        await _audit(db, tasks, user, row, "member_remove", [student_id])


_CSV_FORM = {"type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}}}


@router.post("/{class_id}/members/import", response_model=MemberImportResponse, openapi_extra={
    "requestBody": {"required": True, "content": {"multipart/form-data": {"schema": _CSV_FORM}}},
})
async def import_members(request: Request, response: Response, row: Annotated[Class, Depends(_class_for_patch)],
                         db: Database, user: CurrentUser, tasks: BackgroundTasks) -> MemberImportResponse:
    limit = request.app.state.config_service.get_int("csv.import_max_rows")
    try:
        async with request.form(max_files=1, max_fields=0) as form:
            upload = form.get("file")
            if not isinstance(upload, UploadFile):
                raise InvalidCSV
            records = parse_csv(await upload.read(), limit)
    except (ValueError, HTTPException):
        raise PlatformError(422, "CSV_IMPORT_FAILED", "Invalid CSV import") from None
    minimum = request.app.state.config_service.get_int("auth.password_min_length")
    if minimum > 128:
        raise PlatformError(422, "INVALID_PASSWORD", "Password policy unavailable")
    changed = await import_students(ClassesRepository(db), row.class_id, records, minimum)
    if changed:
        await _audit(db, tasks, user, row, "members_add", changed)
    response.headers["Cache-Control"] = "no-store"
    results = [MemberImportRowResult.model_validate(record, from_attributes=True) for record in records]
    counts = Counter(record.status for record in results)
    return MemberImportResponse(total_rows=len(results), rows=results, created=counts["created"],
                                added=counts["added"], skipped=counts["skipped"], failed=counts["failed"])


async def read_weights(db: Database, class_id: str | None) -> WeightConfigView:
    row = await WeightConfigsRepository(db).current(class_id)
    if row is None:
        raise PlatformError(404, "NOT_FOUND", "Weights not found")
    return WeightConfigView.model_validate(row).model_copy(update={"is_active": True})


async def save_weights(request: Request, body: WeightConfigUpsert, db: Database, actor: UserView,
                       tasks: BackgroundTasks, class_id: str | None) -> WeightConfigView:
    if not body.valid_numbers(await request.body()):
        raise PlatformError(422, "INVALID_CONFIG_VALUE", "Invalid weights")
    row, created, wins = await WeightConfigsRepository(db).save_locked(
        class_id, actor.user_id, body.config_json.model_dump(), body.effective_from,
    )
    if created and actor.role == "admin":
        event = Event(event_id=ClassesRepository.new_id("evt_"), event_type="weight.admin_mutation",
                      actor_id=actor.user_id, aggregate_type="weight_config", aggregate_id=row.weight_config_id,
                      visibility="admin", session_id=None, payload_json={"scope": row.scope, "version": row.version})
        tasks.add_task(bus.notify_committed, await append_event(db, event))
    return WeightConfigView.model_validate(row).model_copy(update={"is_active": wins})


@router.get("/{class_id}/weights")
async def get_class_weights(class_id: str, user: CurrentUser, db: Database) -> WeightConfigView:
    await _class(ClassesRepository(db), user, class_id, staff_only=True)
    return await read_weights(db, class_id)


async def _weight_editor(class_id: str, request: Request, user: CurrentUser, db: Database) -> UserView:
    row = await _class(ClassesRepository(db), user, class_id, staff_only=True, for_update=True)
    await UsersRepository(db).lock_users(user.user_id)
    actor = await get_current_user(request, await deps._bearer(request), db)
    if actor.role != "admin" and not (actor.role == "teacher" and row.teacher_id == actor.user_id):
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    _reject_idempotency_key(request)
    if row.status == "archived":
        raise PlatformError(409, "CONFLICT", "Class archived")
    return actor


@router.put("/{class_id}/weights")
async def put_class_weights(class_id: str, request: Request, body: WeightConfigUpsert, db: Database,
                            actor: Annotated[UserView, Depends(_weight_editor)], tasks: BackgroundTasks) -> WeightConfigView:
    return await save_weights(request, body, db, actor, tasks, class_id)
