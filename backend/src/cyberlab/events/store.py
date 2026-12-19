"""Shared transactional event writer (phase2 §2.5)."""

from copy import deepcopy

from pydantic import ConfigDict, TypeAdapter, ValidationError
from sqlalchemy import cast, insert, literal, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.config import CONFIG_SPEC
from cyberlab.common.config.codec import encode
from cyberlab.db.models.events import Event
from cyberlab.events.types import EVENT_SCHEMAS, effect_scope, revision_value, validate_payload_safety

# Reserve the events relation OID in the database's bigint advisory lock key space.
_LOCK_EVENTS = text("SELECT pg_advisory_xact_lock('public.events'::regclass::oid::bigint)")
_NEXT_SEQ = text("SELECT nextval('public.events_seq_seq')")
_FIELD_ADAPTERS = {
    kind: TypeAdapter(kind, config=ConfigDict(hide_input_in_errors=True))
    for kind in {kind for _, fields in EVENT_SCHEMAS.values() for kind in fields.values()}
}


def validate_event(event: Event, payload: dict) -> tuple[str, bool]:
    if not isinstance(payload, dict):
        raise ValueError("Invalid event payload")
    validate_payload_safety(event.event_type, payload)
    try:
        for name, kind in EVENT_SCHEMAS[event.event_type][1].items():
            _FIELD_ADAPTERS[kind].validate_python(payload.get(name), strict=True)
    except ValidationError:
        raise ValueError("Invalid event payload") from None
    visibility = EVENT_SCHEMAS[event.event_type][0] if event.visibility is None else event.visibility
    if type(visibility) is not str or visibility not in ("student", "teacher", "admin"):
        raise ValueError("Invalid event visibility")
    if event.event_type == "policy.masked" and visibility == "student":
        raise ValueError("Invalid policy.masked visibility")
    revision = event.event_type == "system.config_revision"
    if revision or event.event_type == "system.config_updated" and event.aggregate_type == "system_config":
        key = event.aggregate_id
        if (visibility != "admin" or event.aggregate_type != "system_config" or key not in CONFIG_SPEC
                or event.session_id is not None or not event.actor_id or event.created_at is None):
            raise ValueError("Invalid configuration envelope")
        if revision:
            revision_value(key, payload)
        elif payload != dict(config_key=key, effect_scope=effect_scope(key), updated_by=event.actor_id):
            raise ValueError("Invalid configuration audit")
    if event.event_type == "assignment.mutation":
        ids = (event.event_id, event.aggregate_id, event.actor_id)
        if (visibility != "admin" or event.aggregate_type != "assignment" or event.session_id is not None
                or any(not isinstance(key, str) or not key.strip() or "\0" in key or "flag{" in key.lower()
                       for key in ids)):
            raise ValueError("Invalid assignment audit envelope")
    if event.event_type == "weight.admin_mutation" and (
        visibility != "admin" or event.aggregate_type != "weight_config" or not event.aggregate_id
        or event.session_id is not None or not event.actor_id
    ):
        raise ValueError("Invalid weight audit envelope")
    if event.event_type == "class.admin_mutation" and (
        visibility != "admin" or event.aggregate_type != "class" or not event.aggregate_id
        or event.session_id is not None or not event.actor_id
    ):
        raise ValueError("Invalid class audit envelope")
    if event.event_type == "user.admin_mutation" and (
        visibility != "admin" or event.aggregate_type != "user" or not event.aggregate_id
        or event.session_id is not None or not event.actor_id
    ):
        raise ValueError("Invalid user audit envelope")
    return visibility, revision


async def append_event(tx: AsyncSession, event: Event) -> int:
    """Append within an active caller-owned transaction and return the pending sequence."""
    if not tx.in_transaction() or not tx.is_active:
        raise ValueError("append_event requires an active transaction")

    payload = deepcopy(event.payload_json)
    visibility, revision = validate_event(event, payload)
    values = dict(
        event_id=event.event_id,
        event_type=event.event_type,
        aggregate_type=event.aggregate_type,
        aggregate_id=event.aggregate_id,
        session_id=event.session_id,
        actor_id=event.actor_id,
        visibility=visibility,
        payload_json=payload,
    )
    if event.created_at is not None:
        values["created_at"] = event.created_at

    await tx.execute(_LOCK_EVENTS)
    seq: int = await tx.scalar(_NEXT_SEQ)
    stmt = insert(Event.__table__).inline()
    if revision:
        stmt = stmt.values(payload_json=cast(literal(encode(values.pop("payload_json"))), JSONB))
    await tx.execute(stmt, dict(values, seq=seq))
    return seq
