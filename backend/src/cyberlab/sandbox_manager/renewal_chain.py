"""§3.10.12: correlate a synthetic renewal history with the locked restart projection."""
from dataclasses import dataclass
from uuid import UUID

from .lease import LeaseCheck, LeaseSnapshot, check_lease
from .recovery import _uuid
from .renewal_replay import RenewalCheck, RenewalCommit, RenewalRecord, RenewalView, verify_renewal_replay
from .restart_evidence import RestartCheck, RestartOrigin, RestartSnapshot, check_restart


@dataclass(frozen=True, slots=True, repr=False)
class RenewalBase:
    lease: LeaseSnapshot
    tx: UUID
    committed_at: int


@dataclass(frozen=True, slots=True, repr=False)
class RenewalEvidence:
    commits: tuple[RenewalCommit, ...]
    visible: RenewalView | None


@dataclass(frozen=True, slots=True, repr=False)
class RenewalHistory:
    base: RenewalBase
    planned: tuple[RenewalRecord, ...]
    entries: tuple[RenewalEvidence, ...]


def _verified(history: RenewalHistory, as_of: int) -> bool:
    if not (
        type(history.planned) is tuple and type(history.entries) is tuple
        and history.planned and len(history.planned) == len(history.entries)
    ):
        return False
    for row, proof in zip(history.planned, history.entries, strict=True):
        if type(proof) is not RenewalEvidence:
            return False
        if verify_renewal_replay(row, proof.commits, proof.visible, as_of) is not RenewalCheck.RECORDED:
            return False
    return True


def _linked(expected: RestartOrigin, snapshot: RestartSnapshot, history: RenewalHistory) -> bool:
    base = history.base
    first = history.planned[0]
    if not (
        type(base) is RenewalBase and _uuid(base.tx) and type(base.committed_at) is int
        and expected.committed_at <= base.committed_at <= first.decided_at
        and check_lease(expected.lease, base.lease, first.decided_at, "reconcile", None) is LeaseCheck.WITHIN_LIMITS
        and (base.lease.last_heartbeat_at is None or base.lease.last_heartbeat_at <= base.committed_at)
    ):
        return False

    intents: set[UUID] = set()
    requests: set[tuple[UUID, str, UUID]] = set()
    events: set[str] = set()
    transactions = {base.tx}
    previous, committed_at, seq = base.lease, base.committed_at, 0
    for row, proof in zip(history.planned, history.entries, strict=True):
        commit = proof.commits[0]
        event = row.events[0]
        request = (row.caller, row.operation, row.request_ref)
        if not (
            row.origin == expected.lease and row.before.state == row.after.state == expected.state
            and row.before == previous and committed_at <= row.decided_at
            and row.intent_id not in intents and request not in requests
            and commit.lease_tx not in transactions and event.event_id not in events and event.seq > seq
        ):
            return False
        intents.add(row.intent_id)
        requests.add(request)
        transactions.add(commit.lease_tx)
        events.add(event.event_id)
        previous, committed_at, seq = row.after, commit.committed_at, event.seq

    last = history.entries[-1].commits[0]
    return (
        previous == snapshot.record.lease and last.lease_tx == snapshot.record.tx
        and last.writer == snapshot.writer and last.committed_at == snapshot.record.committed_at
    )


def check_renewal_chain(
    expected: RestartOrigin, snapshot: RestartSnapshot | None, history: RenewalHistory | None, as_of: int,
) -> RestartCheck:
    """The caller must independently establish the interval and completeness of both histories."""
    try:
        result = check_restart(expected, snapshot, as_of)
        if result is RestartCheck.STOP_RECORDED or result is RestartCheck.PENDING:
            return result
        if snapshot is None or type(history) is not RenewalHistory or not _verified(history, as_of):
            return RestartCheck.PENDING
        return result if _linked(expected, snapshot, history) else RestartCheck.PENDING
    except Exception:
        return RestartCheck.PENDING
