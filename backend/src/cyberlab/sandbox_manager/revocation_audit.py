"""§3.10.19: review one synthetic HTTP revocation without authorizing any action."""

from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .proxy_port_evidence import ProxyCheck, ProxyOrigin, ProxyTarget, check_proxy_port
from .runtime import _identifier, _valid_uuid

Versions = tuple[UUID, UUID]


@dataclass(frozen=True, slots=True, repr=False)
class RevocationOrigin:
    proxy: ProxyOrigin
    access_id: UUID
    issued: Versions
    current: Versions
    scope: str
    prepared_at: int
    credential_exp: int
    lease_end: int
    grace_end: int
    expires_at: int
    revoked_at: int


@dataclass(frozen=True, slots=True, repr=False)
class ActivationEvent:
    event_id: str
    seq: int
    event_type: str
    sandbox_id: str
    session_id: str
    trigger: str
    visibility: str


@dataclass(frozen=True, slots=True, repr=False)
class RevocationEvidence:
    target: ProxyTarget
    access_id: UUID
    issued: Versions
    current: Versions
    observed_at: int
    forwarded_at: int | None
    committed_at: int | None
    outcome: str
    effects: tuple[str, ...]
    events: tuple[ActivationEvent, ...]
    redaction: tuple[str, ...]


class RevocationCheck(Enum):
    REJECTED = "rejected"
    PENDING = "pending"


def _versions(origin: RevocationOrigin, evidence: RevocationEvidence) -> bool:
    if not _valid_uuid(origin.access_id) or not _valid_uuid(evidence.access_id) or origin.access_id != evidence.access_id:
        return False
    for pair in (origin.issued, origin.current, evidence.issued, evidence.current):
        if type(pair) is not tuple or len(pair) != 2 or not all(_valid_uuid(value) for value in pair):
            return False
    if origin.issued != evidence.issued or origin.current != evidence.current:
        return False
    if type(origin.scope) is not str or origin.scope not in ("account", "member", "both"):
        return False
    for index, scope in enumerate(("account", "member")):
        if origin.scope in (scope, "both"):
            if origin.current[index] in origin.issued:
                return False
        elif origin.current[index] != origin.issued[index]:
            return False
    return True


def _exact(values: tuple[str, ...], expected: tuple[str, ...]) -> bool:
    return type(values) is tuple and all(type(item) is str for item in values) and values == expected


def _events(events: tuple[ActivationEvent, ...], proxy: ProxyOrigin) -> bool:
    if len(events) != 2:
        return False
    for event, kind in zip(events, ("sandbox.running", "session.activated"), strict=True):
        if type(event) is not ActivationEvent or not _identifier(event.event_id, "evt"):
            return False
        if type(event.seq) is not int or not 0 < event.seq < 2**63:
            return False
        values = event.event_type, event.sandbox_id, event.session_id, event.trigger, event.visibility
        expected = kind, proxy.binding.sandbox_id, proxy.binding.session_id, "range", "student"
        if not _exact(values, expected):
            return False
    first, second = events
    return first.event_id != second.event_id and first.seq < second.seq


def _outcome(origin: RevocationOrigin, evidence: RevocationEvidence) -> bool:
    start, end, revoked = origin.prepared_at, origin.expires_at, origin.revoked_at
    times = (start, end, revoked, origin.credential_exp, origin.lease_end, origin.grace_end, evidence.observed_at)
    if not all(type(t) is int and t >= 0 for t in times):
        return False
    if not start < end <= min(start + 60, origin.credential_exp, origin.lease_end, origin.grace_end):
        return False
    if not start <= revoked <= evidence.observed_at or type(evidence.outcome) is not str:
        return False
    if type(evidence.events) is not tuple or evidence.outcome not in ("blocked", "in_flight", "committed"):
        return False

    delivery = "not_received" if evidence.outcome == "blocked" else "sent_once"
    if not _exact(evidence.effects, (delivery, "old_denied", "closed", "withheld", "no_retry", "no_renew")):
        return False
    forwarded, committed = evidence.forwarded_at, evidence.committed_at
    if evidence.outcome == "blocked":
        return forwarded is None and committed is None and not evidence.events
    if type(forwarded) is not int or not start <= forwarded < min(end, revoked):
        return False
    if evidence.outcome == "in_flight":
        return committed is None and not evidence.events
    return (
        type(committed) is int and forwarded <= committed < min(end, revoked)
        and _events(evidence.events, origin.proxy)
    )


def check_revocation_audit(
    origin: RevocationOrigin | None, evidence: RevocationEvidence | None,
) -> RevocationCheck:
    """Even a consistent audit cannot prove actual revocation or commit."""
    try:
        if type(origin) is not RevocationOrigin or type(evidence) is not RevocationEvidence:
            return RevocationCheck.REJECTED
        if check_proxy_port(origin.proxy, evidence.target) is not ProxyCheck.PENDING:
            return RevocationCheck.REJECTED
        clean = ("events_clean", "errors_clean", "logs_clean", "reports_clean", "artifacts_clean")
        if _versions(origin, evidence) and _outcome(origin, evidence) and _exact(evidence.redaction, clean):
            return RevocationCheck.PENDING
        return RevocationCheck.REJECTED
    except Exception:  # noqa: BLE001 - §3.10.19 rejects all ordinary failures without leaking evidence.
        return RevocationCheck.REJECTED
