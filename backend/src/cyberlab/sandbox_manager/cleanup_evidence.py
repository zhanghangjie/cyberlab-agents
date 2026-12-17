"""§3.10.5: synthetic cleanup evidence only, without authority to release a slot."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .recovery import ClaimCheck, ClaimEvidence, ClaimRecord, _uuid, verify_claims
from .runtime import RuntimeBinding, _valid


class ResourceCheck(Enum):
    COMPLETE = "complete"
    PENDING = "pending"


@dataclass(frozen=True, slots=True, repr=False)
class ResourceTarget:
    binding: RuntimeBinding
    parent_intent_id: UUID
    kind: str
    applicable: bool
    resource_id: str | None


@dataclass(frozen=True, slots=True, repr=False)
class ResourceEvidence:
    target: ResourceTarget
    result: str | None
    verified_at: int | None
    verifier: UUID | None


_KINDS = ("container", "endpoint", "network")


def _valid_target(target: ResourceTarget, binding: RuntimeBinding, parent: UUID) -> bool:
    if (
        type(target) is not ResourceTarget
        or not _valid(target.binding) or not _uuid(target.binding.generation)
        or target.binding != binding
        or not _uuid(target.parent_intent_id) or target.parent_intent_id != parent
        or type(target.kind) is not str or target.kind not in _KINDS
        or type(target.applicable) is not bool
    ):
        return False
    if not target.applicable:
        return target.resource_id is None
    if binding.sandbox_kind == "code_exec" and target.kind == "network":
        return False
    value = target.resource_id
    return (type(value) is str and bool(value) and value.isprintable()
            and not any(char.isspace() for char in value))


def verify_cleanup_evidence(
    binding: RuntimeBinding,
    parent_intent_id: UUID,
    expected: tuple[ResourceTarget, ...],
    evidence: tuple[ResourceEvidence, ...],
    claims: tuple[ClaimRecord, ...],
    claim_evidence: tuple[ClaimEvidence, ...],
    as_of: int,
) -> ResourceCheck:
    """The caller independently establishes inventory coverage and intent ownership."""
    try:
        if verify_claims(binding, claims, claim_evidence, as_of) is not ClaimCheck.COMPLETE:
            return ResourceCheck.PENDING
        if (
            not _uuid(parent_intent_id)
            or type(expected) is not tuple or len(expected) != len(_KINDS)
            or type(evidence) is not tuple or len(evidence) != len(_KINDS)
        ):
            return ResourceCheck.PENDING

        remaining = {}
        for target in expected:
            if not _valid_target(target, binding, parent_intent_id) or target.kind in remaining:
                return ResourceCheck.PENDING
            remaining[target.kind] = target

        # All histories matter, including earlier executors and unrelated resource steps.
        executors = {claim.executor for claim in claims}
        latest = max(item.external_verified_at for item in claim_evidence)
        for item in evidence:
            if type(item) is not ResourceEvidence or not _valid_target(item.target, binding, parent_intent_id):
                return ResourceCheck.PENDING
            target = remaining.pop(item.target.kind, None)
            if target is None or item.target != target:
                return ResourceCheck.PENDING
            required = "released" if target.applicable else "not_applicable"
            if (
                type(item.result) is not str or item.result != required
                or not _uuid(item.verifier) or item.verifier in executors
                or type(item.verified_at) is not int or not latest <= item.verified_at <= as_of
            ):
                return ResourceCheck.PENDING
        return ResourceCheck.COMPLETE
    except Exception:
        return ResourceCheck.PENDING
