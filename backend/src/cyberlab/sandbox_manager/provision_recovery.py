"""§3.10.9: compare synthetic provision evidence across one observation. No execution authority."""
import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum
from uuid import UUID, uuid4

from .recovery import ClaimCheck, ClaimEvidence, ClaimRecord, _uuid, verify_claims
from .runtime import Observation, ReadOnlyRangeRuntime, _read_once
from .startup import StartCheck, StartOrigin, StartSnapshot, check_start


class ProvisionCheck(Enum):
    PENDING = "pending"
    NOT_EXECUTED_ABSENT = "not_executed_absent"
    ENDED_MATCH = "ended_match"


@dataclass(frozen=True, slots=True, repr=False)
class ProvisionView:
    read_id: UUID
    container_id: str
    start: StartSnapshot
    claims: tuple[ClaimRecord, ...]
    evidence: tuple[ClaimEvidence, ...]
    as_of: int


def _valid_view(expected: StartOrigin, target: str, view: ProvisionView) -> bool:
    if not (
        type(view) is ProvisionView and _uuid(view.read_id)
        and type(target) is str and target and target.isprintable() and not any(c.isspace() for c in target)
        and type(view.container_id) is str and view.container_id == target
        and check_start(expected, view.start, view.as_of) is StartCheck.WAITING
        and view.start.record is not view.start.visible and view.start.record.status == "claimed"
        and verify_claims(expected.binding, view.claims, view.evidence, view.as_of) is ClaimCheck.COMPLETE
    ):
        return False
    for claim in view.claims:
        if (
            claim.intent_id != expected.intent_id or claim.step != "container" or claim.attempt_no != 0
            or claim.claimed_at < expected.registered_at or claim.executor == view.start.reader
        ):
            return False
    last = max(view.claims, key=lambda c: c.epoch)
    return last.revoked_at is not None and last.claimed_at <= view.start.record.committed_at <= last.revoked_at


def _unchanged(before: ProvisionView, after: ProvisionView) -> bool:
    old, new = before.start, after.start
    if after is before or new is old or after.as_of < before.as_of:
        return False
    if any(a is b for a in (old.record, old.visible) for b in (new.record, new.visible)):
        return False
    # Each validated history has one intent, step and attempt, with unique epochs.
    return (
        old.record == new.record and old.visible == new.visible
        and old.writer == new.writer and old.reader == new.reader and old.stop_intent_id == new.stop_intent_id
        and {c.epoch: c for c in before.claims} == {c.epoch: c for c in after.claims}
        and {e.record.epoch: e for e in before.evidence} == {e.record.epoch: e for e in after.evidence}
    )


class ProvisionRecovery:
    """Trusted readers establish provenance and rule out intervening changes."""
    __slots__ = ("_runtime", "_reread")

    def __init__(self, runtime: ReadOnlyRangeRuntime, reread: Callable[[UUID], Awaitable[ProvisionView | None]] | None):
        self._runtime = runtime
        self._reread = reread

    async def check(
        self, expected: StartOrigin, container_id: str, before: ProvisionView | None, deadline_ns: int,
    ) -> ProvisionCheck:
        try:
            runtime, reread = self._runtime, self._reread
            if not (
                type(runtime) is ReadOnlyRangeRuntime and callable(reread)
                and type(deadline_ns) is int and deadline_ns >= 0
                and before is not None and _valid_view(expected, container_id, before)
            ):
                return ProvisionCheck.PENDING

            finding = await runtime.observe(expected.binding, container_id, deadline_ns)
            # verify_claims requires every earlier epoch in this group to be not_executed.
            last = max(before.evidence, key=lambda e: e.record.epoch)
            if last.external_result == "not_executed" and finding is Observation.ABSENT:
                candidate = ProvisionCheck.NOT_EXECUTED_ABSENT
            elif last.external_result == "ended" and finding is Observation.MATCH:
                candidate = ProvisionCheck.ENDED_MATCH
            else:
                return ProvisionCheck.PENDING

            request = uuid4()
            if not _uuid(request) or request == before.read_id:
                return ProvisionCheck.PENDING
            start = time.monotonic_ns()
            if type(start) is not int or not 0 <= start < deadline_ns:
                return ProvisionCheck.PENDING
            after, start = await _read_once(reread, request, start, deadline_ns)
            end = time.monotonic_ns()
            if not (
                type(end) is int and start <= end < deadline_ns
                and type(after) is ProvisionView and _uuid(after.read_id) and after.read_id == request
                and _valid_view(expected, container_id, after) and _unchanged(before, after)
            ):
                return ProvisionCheck.PENDING
            return candidate
        except asyncio.CancelledError:
            raise
        except Exception:
            return ProvisionCheck.PENDING
