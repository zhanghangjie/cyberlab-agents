"""§6.8: synthetic verifier records can only yield rejection."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .cleanup_evidence import (
    ResourceCheck, ResourceEvidence, ResourceTarget, verify_cleanup_evidence,
)
from .recovery import ClaimEvidence, ClaimRecord, _uuid
from .runtime import RuntimeBinding, _valid


class VerifierRejection(Enum):
    INVALID = "invalid"
    UNTRUSTED = "untrusted"


@dataclass(frozen=True, slots=True, repr=False)
class VerifierExpectation:
    request_id: UUID
    binding: RuntimeBinding
    parent_intent_id: UUID
    started_at: int
    deadline: int
    sm_id: UUID
    verifier: UUID
    claims: tuple[ClaimRecord, ...]
    targets: tuple[ResourceTarget, ...]


@dataclass(frozen=True, slots=True, repr=False)
class VerifierRecord:
    version: int
    request_id: UUID
    binding: RuntimeBinding
    parent_intent_id: UUID
    observed_at: int
    verifier: UUID
    claim_evidence: tuple[ClaimEvidence, ...]
    resources: tuple[ResourceEvidence, ...]


def _matches(expected: VerifierExpectation, record: VerifierRecord, as_of: int) -> bool:
    return (
        type(record.version) is int and record.version == 1
        and _uuid(expected.request_id) and expected.request_id.version == 4
        and _uuid(record.request_id) and expected.request_id == record.request_id
        and _valid(expected.binding) and _valid(record.binding)
        and expected.binding == record.binding
        and _uuid(expected.parent_intent_id) and _uuid(record.parent_intent_id)
        and expected.parent_intent_id == record.parent_intent_id
        and _uuid(expected.sm_id) and _uuid(expected.verifier) and _uuid(record.verifier)
        and expected.verifier == record.verifier
        and type(expected.started_at) is int and type(expected.deadline) is int
        and type(record.observed_at) is int and type(as_of) is int
        and 0 <= expected.started_at <= record.observed_at <= as_of < expected.deadline
    )


def inspect_verifier_record(
    expected: VerifierExpectation | None, record: VerifierRecord | None, as_of: int,
) -> VerifierRejection:
    """A complete match cannot establish that the source is independent."""
    try:
        if type(expected) is not VerifierExpectation or type(record) is not VerifierRecord:
            return VerifierRejection.INVALID
        if not _matches(expected, record, as_of):
            return VerifierRejection.INVALID

        # This checks exact tuple, member and scalar types before nested comparisons.
        if verify_cleanup_evidence(
            expected.binding, expected.parent_intent_id, expected.targets, record.resources,
            expected.claims, record.claim_evidence, record.observed_at,
        ) is not ResourceCheck.COMPLETE:
            return VerifierRejection.INVALID

        excluded = {expected.sm_id}
        excluded.update(claim.executor for claim in expected.claims)
        if record.verifier in excluded:
            return VerifierRejection.INVALID
        for item in record.claim_evidence:
            if item.revocation_verifier in excluded or item.external_verifier in excluded:
                return VerifierRejection.INVALID
        if any(resource.verifier in excluded for resource in record.resources):
            return VerifierRejection.INVALID
        return VerifierRejection.UNTRUSTED
    except Exception:
        return VerifierRejection.INVALID
