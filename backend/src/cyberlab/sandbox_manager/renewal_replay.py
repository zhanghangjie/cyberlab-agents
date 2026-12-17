"""§3.10.11: verify a historical range renewal without renewing the lease."""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .lease import LeaseCheck, LeaseLimits, LeaseOrigin, LeaseSnapshot, check_lease
from .recovery import _uuid
from .runtime import _identifier


class RenewalCheck(Enum):
    RECORDED = "recorded"
    PENDING = "pending"


@dataclass(frozen=True, slots=True, repr=False)
class RenewedEvent:
    event_id: str
    seq: int
    event_type: str
    aggregate_type: str
    aggregate_id: str
    session_id: str
    actor_id: str | None
    visibility: str
    created_at: int
    sandbox_id: str
    lease_expires_at: int


@dataclass(frozen=True, slots=True, repr=False)
class RenewalRecord:
    origin: LeaseOrigin
    intent_id: UUID
    operation: str
    caller: UUID
    request_ref: UUID
    registered_at: int
    before: LeaseSnapshot
    decided_at: int
    limits: LeaseLimits
    effective_student_limit: int
    effective_host_limit: int
    after: LeaseSnapshot
    events: tuple[RenewedEvent, ...]


@dataclass(frozen=True, slots=True, repr=False)
class RenewalCommit:
    record: RenewalRecord
    intent_tx: UUID
    lease_tx: UUID
    event_tx: UUID
    writer: UUID
    committed_at: int


@dataclass(frozen=True, slots=True, repr=False)
class RenewalView:
    record: RenewalRecord
    tx: UUID
    reader: UUID
    observed_at: int


def _event_ok(record: RenewalRecord, committed_at: int) -> bool:
    if type(record.events) is not tuple or len(record.events) != 1:
        return False
    event = record.events[0]
    binding = record.origin.binding
    return (
        type(event) is RenewedEvent and _identifier(event.event_id, "evt")
        and type(event.seq) is int and 0 < event.seq < 2**63
        and type(event.event_type) is str and event.event_type == "sandbox.renewed"
        and type(event.aggregate_type) is str and event.aggregate_type == "sandbox"
        and type(event.visibility) is str and event.visibility == "student"
        and type(event.aggregate_id) is str and event.aggregate_id == binding.sandbox_id
        and type(event.sandbox_id) is str and event.sandbox_id == binding.sandbox_id
        and type(event.session_id) is str and event.session_id == binding.session_id
        and (event.actor_id is None or _identifier(event.actor_id, "usr"))
        and type(event.created_at) is int and 0 <= event.created_at <= committed_at
        and type(event.lease_expires_at) is int and event.lease_expires_at == record.after.lease_expires_at
    )


def _record_ok(row: RenewalRecord, committed_at: int) -> bool:
    if not (
        type(row) is RenewalRecord and _uuid(row.intent_id) and _uuid(row.caller) and _uuid(row.request_ref)
        and type(row.operation) is str and row.operation == "renew"
        and type(row.effective_student_limit) is int and type(row.effective_host_limit) is int
        and 1 <= row.effective_student_limit <= 100 and row.effective_student_limit <= row.effective_host_limit <= 1000
        and type(row.origin) is LeaseOrigin and type(row.origin.ready_at) is int
        and type(row.registered_at) is int and type(row.decided_at) is int
        and 0 <= row.origin.ready_at <= row.registered_at <= row.decided_at <= committed_at
    ):
        return False
    # Both projections use the original decision time, regardless of when replay is checked.
    decision = row.decided_at
    return (
        check_lease(row.origin, row.before, decision, "renew", row.limits) is LeaseCheck.WITHIN_LIMITS
        and check_lease(row.origin, row.after, decision, "reconcile", None) is LeaseCheck.WITHIN_LIMITS
        and row.after.state == row.before.state and row.after.last_heartbeat_at == decision
        and row.after.effective == row.limits and _event_ok(row, committed_at)
    )


def verify_renewal_replay(
    expected: RenewalRecord, commits: tuple[RenewalCommit, ...], visible: RenewalView | None, as_of: int,
) -> RenewalCheck:
    """The caller establishes authority, provenance and completeness of the original intent history."""
    try:
        if type(commits) is not tuple or len(commits) != 1 or type(visible) is not RenewalView:
            return RenewalCheck.PENDING
        commit = commits[0]
        if not (
            type(commit) is RenewalCommit and _uuid(commit.writer) and _uuid(visible.reader)
            and commit.writer != visible.reader
            and type(commit.committed_at) is int and type(visible.observed_at) is int and type(as_of) is int
            and commit.committed_at <= visible.observed_at <= as_of
            and _uuid(commit.intent_tx) and _uuid(commit.lease_tx) and _uuid(commit.event_tx) and _uuid(visible.tx)
            and commit.intent_tx == commit.lease_tx == commit.event_tx == visible.tx
        ):
            return RenewalCheck.PENDING

        if expected is commit.record or expected is visible.record or commit.record is visible.record:
            return RenewalCheck.PENDING
        rows = (expected, commit.record, visible.record)
        if not all(_record_ok(row, commit.committed_at) for row in rows):
            return RenewalCheck.PENDING
        if expected == commit.record == visible.record:
            return RenewalCheck.RECORDED
        return RenewalCheck.PENDING
    except Exception:
        return RenewalCheck.PENDING
