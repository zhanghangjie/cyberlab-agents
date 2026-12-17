"""R-105 §3.3.17: administrator access to historical ledger rows."""
from base64 import urlsafe_b64encode
from contextlib import suppress
from typing import Annotated, Literal

from fastapi import APIRouter, Depends

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.errors import ApiError
from cyberlab.api.schemas.sessions import SandboxView
from cyberlab.api.v1.admin_users import require_admin
from cyberlab.api.v1.classes import Database, Limit, _after
from cyberlab.common.db.repositories.sandboxes import AdminRevoked, list_admin_sandboxes
from cyberlab.common.instants import input_instant
from cyberlab.domain.auth.models import UserView

router = APIRouter(prefix="/admin/sandboxes")
SandboxState = Literal["provisioning", "ready", "running", "stopping", "destroyed", "failed", "orphaned"]


@router.get("", response_model=Page[SandboxView],
            responses={code: {"model": ApiError} for code in (400, 401, 403, 500, "4XX")})
async def admin_sandboxes(
    user: Annotated[UserView, Depends(require_admin)], db: Database, state: SandboxState | None = None,
    student_id: str | None = None, session_id: str | None = None, kind: Literal["range", "code_exec"] | None = None,
    cursor: str | None = None, limit: Limit = 20,
) -> Page[SandboxView]:
    try:
        if any(not v.strip() or "\0" in v for v in (student_id, session_id) if v is not None):
            raise ValueError
        after = None
        if (key := _after(cursor)) is not None:
            instant, sandbox_id = key.split("|")
            if not sandbox_id or urlsafe_b64encode(f":{key}".encode()).decode() != cursor:
                raise ValueError
            after = input_instant(instant), sandbox_id
    except (ValueError, OverflowError):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    # Raise outside the read context so raw database errors cannot enter the exception chain.
    failure = PlatformError(500, "INTERNAL_ERROR", "Internal server error")
    with suppress(Exception):
        try:
            rows, more = await list_admin_sandboxes(db, user, state=state, student_id=student_id,
                                                    session_id=session_id, kind=kind, after=after, limit=limit)
            boundary = None
            if more:
                key = f":{rows[-1]['created_at'].isoformat()}|{rows[-1]['sandbox_id']}"
                boundary = urlsafe_b64encode(key.encode()).decode()
            return Page[SandboxView](items=rows, next_cursor=boundary)
        except AdminRevoked:
            failure = PlatformError(403, "FORBIDDEN", "Forbidden")
    raise failure
