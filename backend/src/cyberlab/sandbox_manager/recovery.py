"""§3.10.3 offline claim checks. Completeness never authorizes an operation."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .runtime import RuntimeBinding, _valid


class ClaimCheck(Enum):
    COMPLETE = "complete"
    PENDING = "pending"


@dataclass(frozen=True, slots=True, repr=False)
class ClaimRecord:
    binding: RuntimeBinding
    intent_id: UUID
    step: str
    attempt_no: int
    epoch: int
    claimed_at: int
    revoked_at: int | None
    executor: UUID


@dataclass(frozen=True, slots=True, repr=False)
class ClaimEvidence:
    record: ClaimRecord
    revocation_basis: str | None
    revocation_verified_at: int | None
    revocation_verifier: UUID | None
    external_result: str | None
    external_verified_at: int | None
    external_verifier: UUID | None


def _uuid(value: UUID | None) -> bool:
    return type(value) is UUID and type(value.int) is int and 0 < value.int < 2**128


def _valid_record(record: ClaimRecord, binding: RuntimeBinding) -> bool:
    return (
        type(record) is ClaimRecord
        and _valid(record.binding) and _uuid(record.binding.generation) and record.binding == binding
        and _uuid(record.intent_id) and _uuid(record.executor)
        and type(record.step) is str and bool(record.step) and record.step.isprintable()
        and not any(char.isspace() for char in record.step)
        and type(record.attempt_no) is int and 0 <= record.attempt_no <= 3
        and type(record.epoch) is int and 1 <= record.epoch < 2**63
        and type(record.claimed_at) is int and type(record.revoked_at) is int
        and 0 <= record.claimed_at <= record.revoked_at
    )


def _confirmed(item: ClaimEvidence, as_of: int) -> bool:
    record = item.record
    return (
        type(item.revocation_basis) is str and item.revocation_basis in ("stopped", "fenced")
        and type(item.external_result) is str and item.external_result in ("not_executed", "ended")
        and _uuid(item.revocation_verifier) and item.revocation_verifier != record.executor
        and _uuid(item.external_verifier) and item.external_verifier != record.executor
        and type(item.revocation_verified_at) is int and type(item.external_verified_at) is int
        and record.revoked_at is not None
        and record.revoked_at <= item.revocation_verified_at <= item.external_verified_at <= as_of
    )


def _key(record: ClaimRecord) -> tuple[UUID, str, int, int]:
    return record.intent_id, record.step, record.attempt_no, record.epoch


def verify_claims(binding: RuntimeBinding, expected: tuple[ClaimRecord, ...],
                  evidence: tuple[ClaimEvidence, ...], as_of: int) -> ClaimCheck:
    """Compare independently supplied evidence with a trusted, complete claim inventory."""
    try:
        if (
            not _valid(binding) or not _uuid(binding.generation)
            or type(as_of) is not int or as_of < 0
            or type(expected) is not tuple or type(evidence) is not tuple
            or not expected or len(expected) != len(evidence)
        ):
            return ClaimCheck.PENDING

        inventory = {}
        rounds = {}
        for record in expected:
            if not _valid_record(record, binding):
                return ClaimCheck.PENDING
            key = _key(record)
            if key in inventory or rounds.setdefault(record.intent_id, record.attempt_no) != record.attempt_no:
                return ClaimCheck.PENDING
            inventory[key] = record

        checked = {}
        for item in evidence:
            # Validate both inputs before equality or indexing: True compares equal to 1.
            if type(item) is not ClaimEvidence or not _valid_record(item.record, binding):
                return ClaimCheck.PENDING
            key = _key(item.record)
            if key in checked or inventory.get(key) != item.record or not _confirmed(item, as_of):
                return ClaimCheck.PENDING
            checked[key] = item

        # Equal lengths and distinct matching keys establish exact inventory coverage.
        previous = {}
        for key, item in sorted(checked.items()):
            group = key[:3]
            prior = previous.get(group)
            if prior is not None and (
                prior.external_result != "not_executed"
                or prior.external_verified_at > item.record.claimed_at
            ):
                return ClaimCheck.PENDING
            previous[group] = item
        return ClaimCheck.COMPLETE
    except Exception:
        return ClaimCheck.PENDING
