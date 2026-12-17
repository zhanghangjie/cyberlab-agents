"""§3.10.4 synthetic cleanup history. Timing alone never authorizes a retry."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .recovery import ClaimCheck, ClaimEvidence, ClaimRecord, _uuid, verify_claims
from .runtime import RuntimeBinding, _valid


class TimingStatus(Enum):
    PENDING = "pending"
    WAITING = "waiting"
    DUE = "due"
    EXHAUSTED = "exhausted"


@dataclass(frozen=True, slots=True, repr=False)
class CleanupRound:
    binding: RuntimeBinding
    parent_intent_id: UUID
    intent_id: UUID
    attempt_no: int
    registered_at: int
    failure_confirmed_at: int | None


@dataclass(frozen=True, slots=True, repr=False)
class ExpectedRound:
    record: CleanupRound
    claims: tuple[ClaimRecord, ...]


@dataclass(frozen=True, slots=True, repr=False)
class RoundEvidence:
    record: CleanupRound
    claims: tuple[ClaimEvidence, ...]
    next_attempt_at: int | None


@dataclass(frozen=True, slots=True, repr=False)
class CleanupTiming:
    status: TimingStatus
    remaining_us: int | None


_DELAYS_US = (1_000_000, 3_000_000, 9_000_000)
_PENDING = CleanupTiming(TimingStatus.PENDING, None)


def _index(rows, entry_type, binding, parent, as_of):
    """Validate each side before comparing records, including values equal to integers."""
    if type(rows) is not tuple or not 1 <= len(rows) <= 4:
        return None
    entries = {}
    seen = {parent}
    for entry in rows:
        if type(entry) is not entry_type or type(entry.record) is not CleanupRound:
            return None
        record = entry.record
        if not (
            _valid(record.binding) and _uuid(record.binding.generation) and record.binding == binding
            and _uuid(record.parent_intent_id) and record.parent_intent_id == parent
            and _uuid(record.intent_id) and record.intent_id not in seen
            and type(record.attempt_no) is int and 0 <= record.attempt_no < len(rows)
            and record.attempt_no not in entries
            and type(record.registered_at) is int and type(record.failure_confirmed_at) is int
            and 0 <= record.registered_at <= record.failure_confirmed_at <= as_of
        ):
            return None
        entries[record.attempt_no] = entry
        seen.add(record.intent_id)
    return entries


def check_cleanup_timing(
    binding: RuntimeBinding, parent_intent_id: UUID, expected: tuple[ExpectedRound, ...],
    evidence: tuple[RoundEvidence, ...], as_of: int,
) -> CleanupTiming:
    """Check the entire independently supplied inventory, including its last registration."""
    try:
        if not (
            _valid(binding) and _uuid(binding.generation) and _uuid(parent_intent_id)
            and type(as_of) is int and as_of >= 0
        ):
            return _PENDING
        inventory = _index(expected, ExpectedRound, binding, parent_intent_id, as_of)
        proofs = _index(evidence, RoundEvidence, binding, parent_intent_id, as_of)
        if not inventory or not proofs or inventory.keys() != proofs.keys():
            return _PENDING

        due = 0
        for number in range(len(inventory)):
            entry, proof = inventory[number], proofs[number]
            record = entry.record
            if record != proof.record or record.registered_at < due:
                return _PENDING
            failed_at = record.failure_confirmed_at
            if verify_claims(binding, entry.claims, proof.claims, failed_at) is not ClaimCheck.COMPLETE:
                return _PENDING
            # Claim equality is now proven. Check the link to this particular cleanup round.
            if any(c.intent_id != record.intent_id or c.attempt_no != number
                   or c.claimed_at < record.registered_at for c in entry.claims):
                return _PENDING
            if not any(c.external_result == "ended" for c in proof.claims):
                return _PENDING
            if number == 3:
                if proof.next_attempt_at is not None:
                    return _PENDING
                return CleanupTiming(TimingStatus.EXHAUSTED, None)
            due = failed_at + _DELAYS_US[number]
            if type(proof.next_attempt_at) is not int or proof.next_attempt_at != due:
                return _PENDING

        if as_of < due:
            return CleanupTiming(TimingStatus.WAITING, due - as_of)
        return CleanupTiming(TimingStatus.DUE, 0)
    except Exception:
        return _PENDING
