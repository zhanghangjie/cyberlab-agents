"""Event history in the caller's read-only snapshot (§3.3.19)."""
from base64 import urlsafe_b64encode
from json import loads

from sqlalchemy import Text, and_, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.events import EventView
from cyberlab.common.config.codec import decode
from cyberlab.db.models.classes import Class
from cyberlab.db.models.events import Event
from cyberlab.db.models.sessions import Session
from cyberlab.domain.auth.models import UserView
from cyberlab.events.store import validate_event
from cyberlab.events.types import EVENT_SCHEMAS

_AUDITS = {"class.admin_mutation": "class", "user.admin_mutation": "user",
           "assignment.mutation": "assignment", "weight.admin_mutation": "weight_config",
           "system.config_revision": "system_config", "system.config_updated": "system_config"}
_VISIBLE = {"student": ("student",), "teacher": ("student", "teacher"), "admin": ("student", "teacher", "admin")}


def _sessions(user):
    query = select(Session.session_id, Session.student_id)
    if user.role == "student":
        return query.where(Session.student_id == user.user_id)
    if user.role == "teacher":
        return query.join(Class, Class.class_id == Session.class_id).where(Class.teacher_id == user.user_id)
    if user.role != "admin":
        raise PermissionError
    return query


def _event_query(user, *, session_id, event_type, visibility, after, limit):
    sessions = _sessions(user).subquery()
    scope = sessions.c.session_id.is_not(None)
    if user.role == "admin" and session_id is None:
        scope = or_(scope, and_(Event.session_id.is_(None), Event.actor_id.is_not(None), Event.visibility == "admin",
                                tuple_(Event.event_type, Event.aggregate_type).in_(list(_AUDITS.items()))))
    columns = [getattr(Event, key) for key in EventView.model_fields if key != "payload_json"]
    query = (select(*columns, Event.payload_json.cast(Text).label("payload_json"), sessions.c.student_id)
             .outerjoin(sessions, sessions.c.session_id == Event.session_id)
             .where(scope, Event.visibility.in_(_VISIBLE[user.role]), Event.seq > after))
    for field, value in ((Event.session_id, session_id), (Event.event_type, event_type), (Event.visibility, visibility)):
        if value is not None:
            query = query.where(field == value)
    return query.order_by(Event.seq).limit(limit + 1)


def _project(row: Event) -> EventView:
    kind = row.event_type
    if kind not in EVENT_SCHEMAS or not isinstance(row.payload_json, dict):
        raise ValueError("Invalid event")
    if type(row.seq) is not int or not 0 < row.seq < 2**63 or not row.aggregate_type:
        raise ValueError("Invalid event")
    ids = (row.event_id, row.aggregate_type, row.aggregate_id, row.session_id, row.actor_id)
    if any("flag{" in str(v).lower() for v in ids):
        raise ValueError("Invalid event")
    payload = {k: v for k, v in row.payload_json.items() if k in EVENT_SCHEMAS[kind][1]}
    validate_event(row, payload)
    family = kind.partition(".")[0]
    aggregate = "sim_run" if family == "log" else family
    fixed = ("session", "sandbox", "task", "log", "report", "evaluation")
    if kind in _AUDITS:
        if row.aggregate_type != _AUDITS[kind] or row.session_id is not None:
            raise ValueError("Invalid audit")
    elif row.session_id is None or (family in fixed and row.aggregate_type != aggregate):
        raise ValueError("Invalid aggregate")
    for key, expected in (("session_id", row.session_id), (row.aggregate_type + "_id", row.aggregate_id),
                          ("requested_by", row.actor_id), ("updated_by", row.actor_id)):
        if key in payload and payload[key] != expected:
            raise ValueError("Invalid event binding")
    if not row.aggregate_id or (row.session_id is not None and not row.session_id):
        raise ValueError("Invalid event binding")
    if kind == "report.student_confirmed":
        if (row.visibility != "teacher" or not row.actor_id or not row.actor_id.strip()
                or type(payload["version"]) is not int or payload["version"] != 1):
            raise ValueError("Invalid report confirmation")
    if kind == "sandbox.ready":
        payload["endpoint"] = None
    if kind == "sim.stepped":
        alignment = payload["alignment"]
        counts = ("matched_steps", "deviated_steps", "detour_steps")
        if any(type(alignment.get(key)) is not int or alignment[key] < 0 for key in counts):
            raise ValueError("Invalid alignment counts")
        ratio = alignment.get("coverage_ratio")
        verdict = alignment.get("verdict")
        if type(ratio) not in (int, float) or not 0 <= ratio <= 1:
            raise ValueError("Invalid alignment coverage")
        if verdict not in ("on_path", "partial", "off_path"):
            raise ValueError("Invalid alignment verdict")
        payload["alignment"] = {key: alignment[key] for key in (*counts, "coverage_ratio", "verdict")}
    if kind == "sandbox.orphaned":
        payload["last_error"] = "Sandbox cleanup failed"
    fields = {key: getattr(row, key) for key in EventView.model_fields}
    return EventView.model_validate(dict(fields, payload_json=payload), strict=True)


def _project_record(data: dict) -> EventView:
    from decimal import Decimal

    kind, raw = data["event_type"], data["payload_json"]
    if kind == "sim.stepped":
        exact = decode(raw)
        alignment = exact.get("alignment") if isinstance(exact, dict) else None
        ratio = alignment.get("coverage_ratio") if isinstance(alignment, dict) else None
        if type(ratio) not in (int, Decimal) or not 0 <= ratio <= 1:
            raise ValueError("Invalid alignment coverage")
    payload = decode(raw) if kind == "system.config_revision" else loads(raw)
    view = _project(Event(**dict(data, payload_json=payload)))
    if kind == "sim.stepped":
        view.payload_json["alignment"]["coverage_ratio"] = ratio
    return view


async def list_events(db: AsyncSession, user: UserView, *, session_id, event_type, visibility, after, limit):
    if session_id is not None:
        allowed = _sessions(user).where(Session.session_id == session_id)
        if await db.scalar(allowed) is None:
            return None
    query = _event_query(user, session_id=session_id, event_type=event_type,
                         visibility=visibility, after=after, limit=limit)
    rows = (await db.execute(query)).mappings().all()
    items = []
    for record in rows[:limit]:
        data = dict(record)
        owner = data.pop("student_id")
        if data["event_type"] in ("session.started", "session.completing", "log.submitted", "report.student_confirmed"):
            if data["actor_id"] != owner:
                raise ValueError("Invalid student actor")
        items.append(_project_record(data))
    cursor = urlsafe_b64encode(f":{items[-1].seq}".encode()).decode() if len(rows) > limit else None
    return Page[EventView](items=items, next_cursor=cursor)
