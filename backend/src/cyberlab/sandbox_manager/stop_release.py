"""§3.10.14: link a synthetic first heartbeat stop to its destruction and release."""
from .cleanup_evidence import ResourceEvidence, ResourceTarget
from .recovery import ClaimEvidence, ClaimRecord
from .release_evidence import ReleaseCheck, ReleaseCommit, ReleaseRecord, ReleaseView, verify_release_evidence
from .restart_evidence import RestartCheck, RestartOrigin, RestartSnapshot
from .stop_evidence import StopHistory, check_stop_evidence


def verify_stopped_release(
    origin: RestartOrigin, snapshot: RestartSnapshot | None, history: StopHistory | None,
    expected: ReleaseRecord, commits: tuple[ReleaseCommit, ...], visible: ReleaseView | None,
    targets: tuple[ResourceTarget, ...], resources: tuple[ResourceEvidence, ...],
    claims: tuple[ClaimRecord, ...], claim_evidence: tuple[ClaimEvidence, ...], as_of: int,
) -> ReleaseCheck:
    """The caller independently establishes root ownership and when cleanup began."""
    try:
        if check_stop_evidence(origin, snapshot, history, as_of) is not RestartCheck.STOP_RECORDED:
            return ReleaseCheck.PENDING
        release = verify_release_evidence(expected, commits, visible, targets, resources, claims, claim_evidence, as_of)
        if release is not ReleaseCheck.COMPLETE or snapshot is None:
            return ReleaseCheck.PENDING

        stop = snapshot.record
        cutoff = min(expected.destroyed_at, expected.released_at)
        if not (
            origin.lease.binding == expected.binding
            and stop.stop_intent_id == expected.stop_intent_id
            and stop.stop_reason == expected.stop_reason == "heartbeat"
            and stop.tx != commits[0].state_tx
            and expected.reserved_at <= origin.lease.ready_at <= origin.committed_at <= stop.committed_at
            and all(stop.committed_at <= item.verified_at <= cutoff for item in resources)
            and stop.committed_at <= expected.event.created_at
        ):
            return ReleaseCheck.PENDING
        return ReleaseCheck.COMPLETE
    except Exception:
        return ReleaseCheck.PENDING
