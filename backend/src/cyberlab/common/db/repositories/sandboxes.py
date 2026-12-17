"""R-105 §3.3.17: read the 0005 ledger without inferring a live generation."""

import re
from datetime import UTC, datetime

from sqlalchemy import and_, select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.sandbox_sessions import SandboxSession as Sandbox
from cyberlab.db.models.users import User
from cyberlab.domain.auth.models import UserView

_IDS = {"sandbox_id": "sbn", "session_id": "ses", "student_id": "usr", "scenario_id": "scn"}
_IMAGE = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9._:/-]*@)?(sha256:[0-9a-f]{64})")
_STATES = {"provisioning", "ready", "running", "stopping", "destroyed", "failed", "orphaned"}


class AdminRevoked(Exception):
    """The current statement could not establish administrator access."""


def _project(row) -> dict:
    item = {}
    for field, prefix in _IDS.items():
        value = row[field]
        if not re.fullmatch(prefix + r"_[0-7][0-9A-HJKMNP-TV-Z]{25}", value):
            raise ValueError
        item[field] = value

    kind, state = row["sandbox_kind"], row["state"]
    if kind not in ("range", "code_exec") or state not in _STATES:
        raise ValueError
    network = "range_internal_" + item["sandbox_id"] if kind == "range" else "none"
    image = _IMAGE.fullmatch(row["image_ref"])
    if row["network_name"] != network or image is None:
        raise ValueError

    for field in ("created_at", "lease_expires_at", "last_heartbeat_at", "started_at", "destroyed_at"):
        value = row[field]
        if value is None and field != "created_at":
            item[field] = None
        elif isinstance(value, datetime) and value.utcoffset() is not None:
            item[field] = value.astimezone(UTC)
        else:
            raise ValueError
    return dict(item, sandbox_kind=kind, state=state, image_ref=image[1], network_name=network,
                endpoint=None, container_id=None, error_code=None, events_emitted=[])


async def list_admin_sandboxes(
    db: AsyncSession, user: UserView, *, state: str | None, student_id: str | None,
    session_id: str | None, kind: str | None, after: tuple[datetime, str] | None, limit: int,
) -> tuple[list[dict], bool]:
    if user.role != "admin":
        raise AdminRevoked
    # Keep all page predicates on the JOIN so an authorized empty page retains the actor.
    scope = [true()]
    for column, value in ((Sandbox.state, state), (Sandbox.student_id, student_id),
                          (Sandbox.session_id, session_id), (Sandbox.sandbox_kind, kind)):
        if value is not None:
            scope.append(column == value)
    if after is not None:
        scope.append(tuple_(Sandbox.created_at, Sandbox.sandbox_id) < after)
    query = (
        select(
            Sandbox.sandbox_id, Sandbox.session_id, Sandbox.sandbox_kind, Sandbox.student_id,
            Sandbox.scenario_id, Sandbox.state, Sandbox.image_ref, Sandbox.network_name,
            Sandbox.lease_expires_at, Sandbox.last_heartbeat_at, Sandbox.started_at,
            Sandbox.destroyed_at, Sandbox.created_at,
        ).select_from(User).outerjoin(Sandbox, and_(*scope))
        .where(User.user_id == user.user_id, User.role == "admin", User.status == "active",
               User.must_change_password.is_(False))
        .order_by(Sandbox.created_at.desc(), Sandbox.sandbox_id.desc()).limit(limit + 1)
    )
    rows = (await db.execute(query)).mappings().all()
    if not rows:
        raise AdminRevoked
    if len(rows) == 1 and all(value is None for value in rows[0].values()):
        return [], False
    return [_project(row) for row in rows[:limit]], len(rows) > limit
