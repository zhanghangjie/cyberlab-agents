"""Administrator user directory (US-017)."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from cyberlab.api.deps import get_current_user, to_user_view
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import Page
from cyberlab.api.v1.classes import Database, Limit, _after, _page
from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.domain.auth.models import UserView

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
