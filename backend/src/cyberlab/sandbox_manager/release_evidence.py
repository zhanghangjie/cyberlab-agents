"""§3.10.6: synthetic evidence of one heartbeat destruction commit, without side effects."""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .cleanup_evidence import ResourceCheck, ResourceEvidence, ResourceTarget, verify_cleanup_evidence
from .recovery import ClaimEvidence, ClaimRecord, _uuid
from .runtime import RuntimeBinding, _identifier, _valid


class ReleaseCheck(Enum):
    COMPLETE = "complete"
    PENDING = "pending"


@dataclass(frozen=True, slots=True, repr=False)
class DestroyedEvent:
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
    payload_session_id: str
    reason: str
    network_reclaimed: bool


@dataclass(frozen=True, slots=True, repr=False)
class ReleaseRecord:
    binding: RuntimeBinding
    parent_intent_id: UUID
    stop_intent_id: UUID
    stop_reason: str
    reserved_at: int
    state: str
    destroyed_at: int
    released_at: int
    event: DestroyedEvent


@dataclass(frozen=True, slots=True, repr=False)
class ReleaseCommit:
    record: ReleaseRecord
    previous_released_at: int | None
    state_tx: UUID
    slot_tx: UUID
    event_tx: UUID
    writer: UUID
    committed_at: int


@dataclass(frozen=True, slots=True, repr=False)
class ReleaseView:
    record: ReleaseRecord
    tx: UUID
    reader: UUID
    observed_at: int


def _time(value: int) -> bool:
    return type(value) is int and value >= 0


def _record_ok(row: ReleaseRecord, committed_at: int) -> bool:
    if (
        type(row) is not ReleaseRecord or not _valid(row.binding) or not _uuid(row.binding.generation)
        or row.binding.sandbox_kind != "range"
        or not _uuid(row.parent_intent_id) or not _uuid(row.stop_intent_id)
        or row.parent_intent_id == row.stop_intent_id
        or type(row.stop_reason) is not str or row.stop_reason != "heartbeat"
        or type(row.state) is not str or row.state != "destroyed"
        or not all(_time(t) for t in (row.reserved_at, row.destroyed_at, row.released_at))
        or not row.reserved_at <= row.destroyed_at <= committed_at
        or not row.reserved_at <= row.released_at <= committed_at
    ):
        return False
    event = row.event
    return (
        type(event) is DestroyedEvent and _identifier(event.event_id, "evt")
        and type(event.seq) is int and 0 < event.seq < 2**63
        and (event.actor_id is None or type(event.actor_id) is str)
        and _time(event.created_at) and event.created_at <= committed_at
        and all(type(v) is str for v in (event.event_type, event.aggregate_type, event.aggregate_id,
                event.session_id, event.visibility, event.sandbox_id, event.payload_session_id, event.reason))
        and type(event.network_reclaimed) is bool
    )


def verify_release_evidence(
    expected: ReleaseRecord, commits: tuple[ReleaseCommit, ...], visible: ReleaseView | None,
    targets: tuple[ResourceTarget, ...], resources: tuple[ResourceEvidence, ...],
    claims: tuple[ClaimRecord, ...], claim_evidence: tuple[ClaimEvidence, ...], as_of: int,
) -> ReleaseCheck:
    """Compare the independent expectation, full commit history and committed read."""
    try:
        if type(commits) is not tuple or len(commits) != 1 or type(visible) is not ReleaseView:
            return ReleaseCheck.PENDING
        commit = commits[0]
        if (
            type(commit) is not ReleaseCommit or commit.previous_released_at is not None
            or not all(_time(t) for t in (commit.committed_at, visible.observed_at, as_of))
            or not all(_record_ok(r, commit.committed_at) for r in (expected, commit.record, visible.record))
            or not expected == commit.record == visible.record
        ):
            return ReleaseCheck.PENDING

        cutoff = min(expected.destroyed_at, expected.released_at)
        check = verify_cleanup_evidence(expected.binding, expected.parent_intent_id, targets, resources,
                                        claims, claim_evidence, cutoff)
        if check is not ResourceCheck.COMPLETE or not all(target.applicable for target in targets):
            return ReleaseCheck.PENDING

        event = expected.event
        transactions = (commit.state_tx, commit.slot_tx, commit.event_tx, visible.tx)
        if (
            event.event_type != "sandbox.destroyed" or event.aggregate_type != "sandbox"
            or not event.aggregate_id == event.sandbox_id == expected.binding.sandbox_id
            or not event.session_id == event.payload_session_id == expected.binding.session_id
            or event.visibility != "student" or event.reason != expected.stop_reason
            or event.network_reclaimed is not True
            or not all(_uuid(tx) for tx in transactions) or len(set(transactions)) != 1
            or not _uuid(commit.writer) or not _uuid(visible.reader)
            or visible.reader == commit.writer or any(visible.reader == c.executor for c in claims)
            or not commit.committed_at <= visible.observed_at <= as_of
        ):
            return ReleaseCheck.PENDING
        return ReleaseCheck.COMPLETE
    except Exception:
        return ReleaseCheck.PENDING
