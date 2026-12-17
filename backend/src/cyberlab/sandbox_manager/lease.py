"""§3.10.7: check a synthetic range lease without renewing or reclaiming it."""
from dataclasses import dataclass
from enum import Enum

from .recovery import _uuid
from .runtime import RuntimeBinding, _valid

_US = 1_000_000


class LeaseCheck(Enum):
    PENDING = "pending"
    WITHIN_LIMITS = "within_limits"
    TTL = "ttl"
    HEARTBEAT = "heartbeat"


@dataclass(frozen=True, slots=True, repr=False)
class LeaseLimits:
    lease_ttl_seconds: int
    lease_max_seconds: int
    heartbeat_grace_seconds: int


@dataclass(frozen=True, slots=True, repr=False)
class LeaseOrigin:
    binding: RuntimeBinding
    ready_at: int
    created: LeaseLimits


@dataclass(frozen=True, slots=True, repr=False)
class LeaseSnapshot:
    binding: RuntimeBinding
    state: str
    ready_at: int
    last_heartbeat_at: int | None
    lease_expires_at: int
    effective: LeaseLimits


def _limits_ok(limits: LeaseLimits) -> bool:
    if type(limits) is not LeaseLimits:
        return False
    ttl, maximum, grace = limits.lease_ttl_seconds, limits.lease_max_seconds, limits.heartbeat_grace_seconds
    return (
        type(ttl) is int and type(maximum) is int and type(grace) is int
        and 60 <= ttl <= maximum <= 14_400 and 31 <= grace <= 3_600 and grace <= ttl
    )


def _range(binding: RuntimeBinding) -> bool:
    return (
        type(binding) is RuntimeBinding and _uuid(binding.generation)
        and _valid(binding) and binding.sandbox_kind == "range"
    )


def check_lease(
    expected: LeaseOrigin, snapshot: LeaseSnapshot | None, as_of: int, mode: str, current: LeaseLimits | None,
) -> LeaseCheck:
    """Check committed deadlines first. The caller establishes provenance and commit visibility."""
    try:
        if not (
            type(mode) is str and mode in ("reconcile", "renew") and type(as_of) is int
            and type(expected) is LeaseOrigin and type(snapshot) is LeaseSnapshot
            and _range(expected.binding) and _range(snapshot.binding) and expected.binding == snapshot.binding
            and type(snapshot.state) is str and snapshot.state in ("ready", "running")
            and type(expected.ready_at) is int and type(snapshot.ready_at) is int
            and 0 <= expected.ready_at == snapshot.ready_at and type(snapshot.lease_expires_at) is int
            and _limits_ok(expected.created) and _limits_ok(snapshot.effective)
        ):
            return LeaseCheck.PENDING

        start = expected.ready_at
        effective = snapshot.effective
        signal = snapshot.last_heartbeat_at
        if signal is None:
            if effective != expected.created:
                return LeaseCheck.PENDING
            signal = start
        if type(signal) is not int or not start <= signal <= as_of:
            return LeaseCheck.PENDING

        # The creation TTL and the last committed absolute limit jointly cap expiry.
        limit = start + effective.lease_max_seconds * _US
        expiry = snapshot.lease_expires_at
        if expiry < signal or expiry != min(signal + expected.created.lease_ttl_seconds * _US, limit):
            return LeaseCheck.PENDING
        if as_of > expiry or as_of > limit:
            return LeaseCheck.TTL
        if as_of > signal + effective.heartbeat_grace_seconds * _US:
            return LeaseCheck.HEARTBEAT
        if mode == "reconcile":
            return LeaseCheck.WITHIN_LIMITS

        if current is None or not _limits_ok(current):
            return LeaseCheck.PENDING
        if as_of > start + current.lease_max_seconds * _US:
            return LeaseCheck.TTL
        if as_of > signal + current.heartbeat_grace_seconds * _US:
            return LeaseCheck.HEARTBEAT
        return LeaseCheck.WITHIN_LIMITS
    except Exception:
        return LeaseCheck.PENDING
