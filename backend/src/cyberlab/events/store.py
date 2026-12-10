"""Shared transactional event writer (phase2 §2.5)."""

from copy import deepcopy

from sqlalchemy import insert, text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.events import Event
from cyberlab.events.types import validate_payload_safety

# Reserve the events relation OID in the database's bigint advisory lock key space.
_LOCK_EVENTS = text("SELECT pg_advisory_xact_lock('public.events'::regclass::oid::bigint)")
_NEXT_SEQ = text("SELECT nextval('public.events_seq_seq')")


async def append_event(tx: AsyncSession, event: Event) -> int:
    """Append within an active caller-owned transaction and return the pending sequence."""
    if not tx.in_transaction() or not tx.is_active:
        raise ValueError("append_event requires an active transaction")

    payload = deepcopy(event.payload_json)
    validate_payload_safety(event.event_type, payload)
    values = dict(
        event_id=event.event_id,
        event_type=event.event_type,
        aggregate_type=event.aggregate_type,
        aggregate_id=event.aggregate_id,
        session_id=event.session_id,
        actor_id=event.actor_id,
        visibility=event.visibility,
        payload_json=payload,
    )
    if event.created_at is not None:
        values["created_at"] = event.created_at

    await tx.execute(_LOCK_EVENTS)
    seq: int = await tx.scalar(_NEXT_SEQ)
    await tx.execute(insert(Event.__table__).inline(), dict(values, seq=seq))
    return seq
