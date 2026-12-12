"""Read-only class and member API (phase2 §3.3.2)."""

from base64 import b64decode, urlsafe_b64encode
from collections.abc import Callable
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.api.deps import get_current_user, get_db_session
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import ClassMemberView, ClassStatus, ClassView, MemberStatus, Page
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.db.models.classes import Class
from cyberlab.domain.auth.models import UserView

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


async def _class(repo: ClassesRepository, user: UserView, class_id: str, *, members: bool = False) -> Class:
    row = await repo.get(user.user_id, user.role, class_id) if not (members and user.role == "student") else None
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


@router.get("/{class_id}", response_model=ClassView)
async def get_class(class_id: str, user: CurrentUser, db: Database) -> ClassView:
    return ClassView.model_validate(await _class(ClassesRepository(db), user, class_id))


@router.get("/{class_id}/members", response_model=Page[ClassMemberView])
async def list_members(class_id: str, user: CurrentUser, db: Database, status: MemberStatus = "active",
                       q: str | None = None, limit: Limit = 20, cursor: str | None = None) -> Page[ClassMemberView]:
    repo = ClassesRepository(db)
    await _class(repo, user, class_id, members=True)
    rows = await repo.members(class_id, status, q, _after(cursor), limit + 1)
    return _page([ClassMemberView.model_validate(row) for row in rows], limit, lambda item: item.student_id)
