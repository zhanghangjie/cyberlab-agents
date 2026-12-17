"""R-105/106 §3.3.17–18: read the 0005 ledger without inferring a live generation."""

import re
from datetime import UTC, datetime

from sqlalchemy import and_, false, select, true, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.sandbox_sessions import SandboxSession as Sandbox
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.users import User
from cyberlab.domain.auth.models import UserView

_IDS = {"sandbox_id": "sbn", "session_id": "ses", "student_id": "usr", "scenario_id": "scn"}
_IMAGE = re.compile(r"(?:[A-Za-z0-9][A-Za-z0-9._:/-]*@)?(sha256:[0-9a-f]{64})")
_STATES = {"provisioning", "ready", "running", "stopping", "destroyed", "failed", "orphaned"}


class AdminRevoked(Exception):
    """The current statement could not establish administrator access."""


class SandboxForbidden(Exception):
    """Revoked actor or inaccessible record, without distinguishing existence."""


def _project(row, *, admin: bool) -> dict:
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
    if row["network_name"] != network:
        raise ValueError
    image_ref = "[REDACTED]"
    if admin:
        image = _IMAGE.fullmatch(row["image_ref"])
        if image is None:
            raise ValueError
        image_ref = image[1]

    for field in ("created_at", "lease_expires_at", "last_heartbeat_at", "started_at", "destroyed_at"):
        value = row[field]
        if value is None and field != "created_at":
            item[field] = None
        elif isinstance(value, datetime) and value.utcoffset() is not None:
            item[field] = value.astimezone(UTC)
        else:
            raise ValueError
    return dict(item, sandbox_kind=kind, state=state, image_ref=image_ref, network_name=network,
                endpoint=None, container_id=None, error_code=None, events_emitted=[])


def _ledger_query(user: UserView, scope):
    columns = [
        Sandbox.sandbox_id, Sandbox.session_id, Sandbox.sandbox_kind, Sandbox.student_id,
        Sandbox.scenario_id, Sandbox.state, Sandbox.network_name, Sandbox.lease_expires_at,
        Sandbox.last_heartbeat_at, Sandbox.started_at, Sandbox.destroyed_at, Sandbox.created_at,
    ]
    if user.role == "admin":
        columns.append(Sandbox.image_ref)
    return select(*columns).select_from(User).outerjoin(Sandbox, and_(*scope)).where(
        User.user_id == user.user_id, User.role == user.role, User.status == "active",
        User.must_change_password.is_(False),
    )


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
        _ledger_query(user, scope)
        .order_by(Sandbox.created_at.desc(), Sandbox.sandbox_id.desc()).limit(limit + 1)
    )
    rows = (await db.execute(query)).mappings().all()
    if not rows:
        raise AdminRevoked
    if len(rows) == 1 and all(value is None for value in rows[0].values()):
        return [], False
    return [_project(row, admin=True) for row in rows[:limit]], len(rows) > limit


async def read_sandbox_detail(db: AsyncSession, user: UserView, sandbox_id: str) -> dict | None:
    """Only an authorized administrator can receive None for an unknown sandbox."""
    scope = [false() if "\0" in sandbox_id else Sandbox.sandbox_id == sandbox_id]
    if user.role != "admin":
        visible = select(Session.session_id).select_from(Session).join(
            Assignment, Assignment.assignment_id == Session.assignment_id,
        ).where(
            Session.session_id == Sandbox.session_id, Session.student_id == Sandbox.student_id,
            Session.scenario_id == Sandbox.scenario_id, Assignment.class_id == Session.class_id,
            Assignment.scenario_id == Session.scenario_id,
        )
        if user.role == "student":
            visible = visible.where(Session.student_id == user.user_id)
        elif user.role == "teacher":
            visible = visible.join(Class, Class.class_id == Session.class_id).where(Class.teacher_id == user.user_id)
        else:
            raise SandboxForbidden
        scope.append(visible.correlate(Sandbox).exists())

    row = (await db.execute(_ledger_query(user, scope))).mappings().one_or_none()
    if row is None:
        raise SandboxForbidden
    if row["sandbox_id"] is None and all(value is None for value in row.values()):
        if user.role == "admin":
            return None
        raise SandboxForbidden
    if row["sandbox_id"] != sandbox_id:
        raise ValueError
    return _project(row, admin=user.role == "admin")
