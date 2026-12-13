"""Short-lived authorization snapshots for the event stream (§3.7)."""
import re
from dataclasses import dataclass
from typing import Literal

from fastapi import Request
from sqlalchemy import func, select, text

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.db.models.classes import Class
from cyberlab.db.models.events import Event
from cyberlab.db.models.sessions import Session

Scope = Literal["session", "class"]
_VISIBLE = {"student": ("student",), "teacher": ("student", "teacher"), "admin": ("student", "teacher", "admin")}


def last_id(request: Request) -> int | None:
    values = request.headers.getlist("last-event-id")
    if not values:
        return None
    if len(values) != 1 or not re.fullmatch("[0-9]{1,19}", values[0]) or int(values[0]) >= 2**63:
        raise PlatformError(400, "INVALID_LAST_EVENT_ID", "Invalid Last-Event-ID")
    return int(values[0])


@dataclass(repr=False)
class Subscription:
    request: Request
    scope: Scope
    target: str
    cursor: int = 0
    role: str | None = None

    async def read(self) -> list[Event]:
        """First call authorizes and fixes the watermark before HTTP 200; later calls fetch one batch."""
        async with deps._session_factory() as db:
            await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
            user = await deps.get_current_user(self.request, await deps._bearer(self.request), db)
            denied = PlatformError(403, "FORBIDDEN", "Forbidden")
            if (self.role and self.role != user.role) or "\0" in self.target:
                raise denied
            query = select(Event)
            if self.scope == "session":
                session = await db.get(Session, self.target)
                if not session or (user.role == "student" and session.student_id != user.user_id):
                    raise denied
                class_id = session.class_id
                query = query.where(Event.session_id == self.target)
            else:
                if user.role == "student":
                    raise denied
                class_id = self.target
                query = query.join(Session, Session.session_id == Event.session_id).where(Session.class_id == class_id)
            group = await db.get(Class, class_id)
            if not group or (user.role == "teacher" and group.teacher_id != user.user_id):
                raise denied
            if self.role is None:
                cursor = last_id(self.request)
                if cursor is None:
                    cursor = await db.scalar(select(func.max(Event.seq))) or 0
                self.cursor, self.role = cursor, user.role
                return []
            query = query.where(Event.seq > self.cursor, Event.visibility.in_(_VISIBLE[self.role]))
            return list(await db.scalars(query.order_by(Event.seq).limit(500)))
