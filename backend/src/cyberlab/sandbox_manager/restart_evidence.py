"""§3.10.10: synthetic restart evidence. A matching state does not authorize adoption."""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .lease import LeaseCheck, LeaseOrigin, LeaseSnapshot, _limits_ok, _range, check_lease
from .recovery import _uuid


class RestartCheck(Enum):
    PENDING = "pending"
    STOP_RECORDED = "stop_recorded"
    SAME_READY = "same_ready"
    SAME_RUNNING = "same_running"
    TTL = "ttl"
    HEARTBEAT = "heartbeat"


@dataclass(frozen=True, slots=True, repr=False)
class RestartOrigin:
    lease: LeaseOrigin
    state: str
    session_status: str
    committed_at: int


@dataclass(frozen=True, slots=True, repr=False)
class RestartRecord:
    original: RestartOrigin
    lease: LeaseSnapshot | None
    session_status: str | None
    stop_intent_id: UUID | None
    stop_reason: str | None
    tx: UUID
    committed_at: int


@dataclass(frozen=True, slots=True, repr=False)
class RestartSnapshot:
    record: RestartRecord
    visible: RestartRecord
    writer: UUID
    reader: UUID
    observed_at: int


def _origin_ok(original: RestartOrigin) -> bool:
    return (
        type(original) is RestartOrigin and type(original.lease) is LeaseOrigin
        and _range(original.lease.binding) and _limits_ok(original.lease.created)
        and type(original.lease.ready_at) is int and type(original.committed_at) is int
        and 0 <= original.lease.ready_at <= original.committed_at
        and type(original.state) is str and type(original.session_status) is str
        and (original.state, original.session_status) in (("ready", "provisioning"), ("running", "active"))
    )


def _record_ok(row: RestartRecord) -> bool:
    if not (
        type(row) is RestartRecord and _origin_ok(row.original)
        and _uuid(row.tx) and type(row.committed_at) is int
    ):
        return False
    lease, reason = row.lease, row.stop_reason
    if row.stop_intent_id is not None or reason is not None:
        return (
            _uuid(row.stop_intent_id) and type(reason) is str and bool(reason)
            and reason.isprintable() and not any(c.isspace() for c in reason)
            and lease is None and row.session_status is None
        )
    # Validate both projections before dataclass equality can conflate bool and int.
    return (
        type(lease) is LeaseSnapshot and _range(lease.binding) and _limits_ok(lease.effective)
        and type(lease.ready_at) is int and type(lease.lease_expires_at) is int
        and type(lease.state) is str and lease.state == row.original.state
        and type(row.session_status) is str and row.session_status == row.original.session_status
        and (lease.last_heartbeat_at is None or (
            type(lease.last_heartbeat_at) is int and lease.last_heartbeat_at <= row.committed_at
        ))
    )


def check_restart(expected: RestartOrigin, snapshot: RestartSnapshot | None, as_of: int) -> RestartCheck:
    """The source establishes authorization, completeness and lock-time visibility."""
    try:
        if not (
            type(snapshot) is RestartSnapshot and _origin_ok(expected)
            and type(as_of) is int and type(snapshot.observed_at) is int and snapshot.observed_at == as_of
            and _uuid(snapshot.writer) and _uuid(snapshot.reader) and snapshot.writer != snapshot.reader
            and snapshot.record is not snapshot.visible
            and _record_ok(snapshot.record) and _record_ok(snapshot.visible)
        ):
            return RestartCheck.PENDING
        record = snapshot.record
        if not (
            expected == record.original and record == snapshot.visible
            and expected.committed_at <= record.committed_at <= as_of
        ):
            return RestartCheck.PENDING
        if record.stop_intent_id is not None:
            return RestartCheck.STOP_RECORDED

        result = check_lease(expected.lease, record.lease, as_of, "reconcile", None)
        if result is LeaseCheck.WITHIN_LIMITS:
            return RestartCheck.SAME_READY if expected.state == "ready" else RestartCheck.SAME_RUNNING
        if result is LeaseCheck.TTL:
            return RestartCheck.TTL
        if result is LeaseCheck.HEARTBEAT:
            return RestartCheck.HEARTBEAT
        return RestartCheck.PENDING
    except Exception:
        return RestartCheck.PENDING
