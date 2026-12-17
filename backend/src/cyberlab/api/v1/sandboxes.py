"""R-106 §3.3.18: scoped ledger detail without runtime access."""
from contextlib import suppress

from fastapi import APIRouter

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.errors import ApiError
from cyberlab.api.schemas.sessions import SandboxView
from cyberlab.api.v1.classes import CurrentUser, Database
from cyberlab.common.db.repositories.sandboxes import (
    SandboxForbidden,
    read_sandbox_detail,
)

router = APIRouter(prefix="/sandboxes")


@router.get("/{sandbox_id}", response_model=SandboxView,
            responses={code: {"model": ApiError} for code in (401, 403, 404, 500, "4XX")})
async def sandbox_detail(sandbox_id: str, user: CurrentUser, db: Database) -> SandboxView:
    # Keep read and validation exceptions out of the public error chain.
    failure = PlatformError(500, "INTERNAL_ERROR", "Internal server error")
    with suppress(Exception):
        try:
            row = await read_sandbox_detail(db, user, sandbox_id)
            if row is not None:
                return SandboxView.model_validate(row, strict=True)
            if user.role != "admin":
                raise SandboxForbidden
            failure = PlatformError(404, "SANDBOX_NOT_FOUND", "Sandbox not found")
        except SandboxForbidden:
            failure = PlatformError(403, "FORBIDDEN", "Forbidden")
    raise failure
