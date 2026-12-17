"""§3.10.17: compare an approved synthetic image and the original creation limits."""

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import TypeGuard

from .runtime import RuntimeBinding, _valid


@dataclass(frozen=True, slots=True, repr=False)
class ImageRegistration:
    binding: RuntimeBinding
    kind: str
    image_ref: str


@dataclass(frozen=True, slots=True, repr=False)
class ProvisionLimits:
    binding: RuntimeBinding
    image_ref: str
    cpu_cores: int | Decimal
    memory_mb: int
    pids_limit: int


class ProvisionLimitsCheck(Enum):
    REJECTED = "rejected"
    PENDING = "pending"


def _valid_image(value: str) -> bool:
    return (
        type(value) is str and bool(value) and value.isprintable()
        and not any(char.isspace() for char in value)
    )


def _valid_cpu(value: int | Decimal) -> bool:
    if type(value) is int:
        return 1 <= value <= 16
    return type(value) is Decimal and value.is_finite() and Decimal("0.1") <= value <= 16


def _valid_limits(plan: ProvisionLimits | None) -> TypeGuard[ProvisionLimits]:
    return (
        type(plan) is ProvisionLimits
        and _valid(plan.binding) and plan.binding.sandbox_kind == "range"
        and _valid_image(plan.image_ref)
        and _valid_cpu(plan.cpu_cores)
        and type(plan.memory_mb) is int and 64 <= plan.memory_mb <= 65536
        and type(plan.pids_limit) is int and 16 <= plan.pids_limit <= 4096
    )


def check_provision_limits(
    registration: ImageRegistration | None,
    snapshot: ProvisionLimits | None,
    candidate: ProvisionLimits | None,
) -> ProvisionLimitsCheck:
    """Exact agreement cannot establish provenance or authorize provisioning."""
    try:
        if (
            type(registration) is not ImageRegistration
            or type(registration.kind) is not str or registration.kind != "web_attack"
            or not _valid(registration.binding) or registration.binding.sandbox_kind != "range"
            or not _valid_image(registration.image_ref)
            or not _valid_limits(snapshot) or not _valid_limits(candidate)
        ):
            return ProvisionLimitsCheck.REJECTED

        # All fields have exact types. Decimal compares equal integers without rounding.
        if (
            registration.binding != snapshot.binding
            or registration.image_ref != snapshot.image_ref
            or snapshot != candidate
        ):
            return ProvisionLimitsCheck.REJECTED
        return ProvisionLimitsCheck.PENDING
    except Exception:  # noqa: BLE001 - §3.10.17 requires silent rejection of all ordinary failures.
        return ProvisionLimitsCheck.REJECTED
