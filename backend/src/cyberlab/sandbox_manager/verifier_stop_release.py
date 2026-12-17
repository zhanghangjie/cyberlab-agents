"""§6.10: link one synthetic verifier record to a heartbeat stop and release."""

from .release_evidence import ReleaseCheck, ReleaseCommit, ReleaseRecord, ReleaseView
from .restart_evidence import RestartOrigin, RestartSnapshot
from .stop_evidence import StopHistory
from .stop_release import verify_stopped_release
from .verifier_record import (
    VerifierExpectation,
    VerifierRecord,
    VerifierRejection,
    inspect_verifier_record,
)


def inspect_stopped_release(
    expected: VerifierExpectation | None,
    record: VerifierRecord | None,
    origin: RestartOrigin,
    snapshot: RestartSnapshot | None,
    history: StopHistory | None,
    release: ReleaseRecord,
    commits: tuple[ReleaseCommit, ...],
    visible: ReleaseView | None,
    as_of: int,
) -> VerifierRejection:
    """Consistent evidence remains untrusted and cannot authorize release."""
    try:
        rejection = inspect_verifier_record(expected, record, as_of)
        if rejection is not VerifierRejection.UNTRUSTED or expected is None or record is None:
            return VerifierRejection.INVALID

        result = verify_stopped_release(
            origin, snapshot, history, release, commits, visible,
            expected.targets, record.resources, expected.claims, record.claim_evidence, as_of,
        )
        if result is not ReleaseCheck.COMPLETE:
            return VerifierRejection.INVALID

        # Both checks have validated exact nested types before cross-record comparisons.
        if not (
            expected.binding == record.binding == release.binding
            and expected.parent_intent_id == record.parent_intent_id == release.parent_intent_id
        ):
            return VerifierRejection.INVALID
        return VerifierRejection.UNTRUSTED
    except Exception:  # noqa: BLE001 - §6.10 rejects all ordinary failures without disclosing evidence.
        return VerifierRejection.INVALID
