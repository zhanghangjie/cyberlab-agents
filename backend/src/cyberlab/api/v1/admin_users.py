"""Administrator user directory (US-017)."""

import secrets
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from cyberlab.api import deps
from cyberlab.api.deps import get_current_user, to_user_view
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.admin_users import (
    UserCreatedResponse,
    UserCreateRequest,
    UserPatchRequest,
)
from cyberlab.api.schemas.classes import Page
from cyberlab.api.v1.classes import Database, Limit, _after, _page
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.db.models.events import Event
from cyberlab.db.models.users import User
from cyberlab.domain.auth.models import UserView
from cyberlab.domain.auth.password import hash_password_async
from cyberlab.events import bus
from cyberlab.events.store import append_event

router = APIRouter(prefix="/admin/users")


async def require_admin(user: Annotated[UserView, Depends(get_current_user)]) -> UserView:
    if user.role != "admin":
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return user


@router.get("", response_model=Page[UserView], dependencies=[Depends(require_admin)])
async def list_users(
    db: Database, role: Literal["student", "teacher", "admin"] | None = None,
    status: Literal["active", "disabled"] | None = None, q: str | None = None,
    cursor: str | None = None, limit: Limit = 20,
) -> Page[UserView]:
    users = await UsersRepository(db).list_users(role, status, q, _after(cursor), limit + 1)
    return _page([to_user_view(u) for u in users], limit, lambda u: u.user_id)


async def write_admin(request: Request, user: Annotated[UserView, Depends(require_admin)]) -> UserView:
    if "idempotency-key" in request.headers:
        raise PlatformError(400, "VALIDATION_ERROR", "Unsupported Idempotency-Key")
    return user


Admin = Annotated[UserView, Depends(write_admin)]


async def lock_and_recheck(request: Request, db: Database, actor: UserView, *targets: str) -> dict[str, User]:
    locked = await UsersRepository(db).lock_users(actor.user_id, *targets)
    await require_admin(await get_current_user(request, await deps._bearer(request), db))
    return locked


async def credentials(request: Request, supplied: str | None = None) -> tuple[str, str | None]:
    minimum = max(8, request.app.state.config_service.get_int("auth.password_min_length"))
    if minimum > 128 or supplied is not None and len(supplied) < minimum:
        raise PlatformError(422, "INVALID_PASSWORD", "Password does not meet policy")
    if supplied is not None:
        return await hash_password_async(supplied), None
    temporary = secrets.token_urlsafe(96)[:max(24, minimum)]
    return await hash_password_async(temporary), temporary


async def save_and_audit(db: Database, tasks: BackgroundTasks, actor: UserView, user: User,
                         operation: str, fields: tuple[str, ...] = ()) -> None:
    if not await UsersRepository(db).save_managed_user(user):
        raise PlatformError(409, "USER_EXISTS", "User already exists")
    event = Event(event_id=ClassesRepository.new_id("evt_"), event_type="user.admin_mutation",
                  aggregate_type="user", aggregate_id=user.user_id, actor_id=actor.user_id,
                  session_id=None, visibility="admin",
                  payload_json={"operation": operation, "changed_fields": sorted(fields)})
    tasks.add_task(bus.notify_committed, await append_event(db, event))


@router.post("", response_model=UserCreatedResponse, status_code=201)
async def create_user(request: Request, response: Response, body: UserCreateRequest,
                      actor: Admin, db: Database, tasks: BackgroundTasks) -> UserCreatedResponse:
    digest, temporary = await credentials(request, body.initial_password)
    await lock_and_recheck(request, db, actor)
    user = User(user_id=ClassesRepository.new_id("usr_"), password_hash=digest,
                must_change_password=True, **body.model_dump(exclude={"initial_password"}))
    await save_and_audit(db, tasks, actor, user, "create")
    response.headers["Cache-Control"] = "no-store"
    return UserCreatedResponse(user=to_user_view(user), initial_password=temporary)


async def locked_target(request: Request, db: Database, actor: UserView, user_id: str) -> User:
    targets = () if "\0" in user_id else (user_id,)
    locked = await lock_and_recheck(request, db, actor, *targets)
    if user_id not in locked:
        raise PlatformError(404, "NOT_FOUND", "User not found")
    return locked[user_id]


@router.patch("/{user_id}", response_model=UserView)
async def patch_user(user_id: str, body: UserPatchRequest, request: Request, db: Database,
                     actor: Admin, tasks: BackgroundTasks) -> UserView:
    user = await locked_target(request, db, actor, user_id)
    changes = {key: value for key, value in body.model_dump(exclude_unset=True).items()
               if getattr(user, key) != value}
    if not changes:
        return to_user_view(user)
    # The locked active actor remains an administrator, including during concurrent demotions.
    if actor.user_id == user_id and ("role" in changes or "status" in changes):
        raise PlatformError(409, "CONFLICT", "Cannot revoke own access")
    if "role" in changes and await UsersRepository(db).has_active_assignment(user):
        raise PlatformError(409, "CONFLICT", "User has an active class association")
    for key, value in changes.items():
        setattr(user, key, value)
    await save_and_audit(db, tasks, actor, user, "patch", tuple(changes))
    return to_user_view(user)


@router.post("/{user_id}/reset-password", response_model=UserCreatedResponse)
async def reset_password(user_id: str, request: Request, response: Response, db: Database,
                         actor: Admin, tasks: BackgroundTasks) -> UserCreatedResponse:
    previous = await UsersRepository(db).get_by_id(user_id) if "\0" not in user_id else None
    # Capture before populate_existing refreshes the identity map under the lock.
    expected = previous.password_hash if previous else None
    user = await locked_target(request, db, actor, user_id)
    if user_id == actor.user_id or user.auth_provider != "local" or user.password_hash != expected:
        raise PlatformError(409, "CONFLICT", "Password reset unavailable")
    digest, temporary = await credentials(request)
    user.password_hash = digest
    user.must_change_password = True
    await save_and_audit(db, tasks, actor, user, "reset_password")
    response.headers["Cache-Control"] = "no-store"
    return UserCreatedResponse(user=to_user_view(user), initial_password=temporary)
