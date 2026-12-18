"""§3.10.20–21: read-only lifecycle review, without execution or replay authority."""
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Literal
from uuid import UUID, uuid4

from .lease import _range
from .provision_recovery import ProvisionCheck, ProvisionRecovery, ProvisionView
from .recovery import _uuid
from .renewal_chain import RenewalEvidence, RenewalHistory, check_renewal_chain
from .renewal_replay import RenewalCheck, RenewalRecord, verify_renewal_replay
from .restart_evidence import RestartCheck, RestartOrigin, RestartSnapshot, check_restart
from .runtime import ObservationQuery, ObservationSample, ReadOnlyRangeRuntime, RuntimeBinding
from .startup import StartCheck, StartOrigin, StartSnapshot, _origin_ok, check_start
from .stop_evidence import StopHistory, check_stop_evidence
from .verifier_source import _distinct


@dataclass(frozen=True, slots=True, repr=False)
class LifecycleKey:
    binding: RuntimeBinding
    intent_id: UUID
    operation: str
    caller: UUID
    request_ref: UUID


@dataclass(frozen=True, slots=True, repr=False)
class StartCase:
    origin: StartOrigin
    snapshot: StartSnapshot
    as_of: int


@dataclass(frozen=True, slots=True, repr=False)
class RecoveryCase:
    origin: StartOrigin
    container_id: str
    before: ProvisionView


@dataclass(frozen=True, slots=True, repr=False)
class RenewalCase:
    expected: RenewalRecord
    evidence: RenewalEvidence
    as_of: int


@dataclass(frozen=True, slots=True, repr=False)
class RestartCase:
    origin: RestartOrigin
    snapshot: RestartSnapshot
    history: StopHistory | RenewalHistory | Literal["no_renewals"]
    as_of: int


@dataclass(frozen=True, slots=True, repr=False)
class LifecycleRead:
    read_id: UUID
    key: LifecycleKey
    data: StartCase | RecoveryCase | RenewalCase | RestartCase


@dataclass(frozen=True, slots=True, repr=False)
class LifecycleSource:
    read: Callable[[str, UUID], LifecycleRead | None]
    observe: Callable[[ObservationQuery], Awaitable[ObservationSample | None]] | None
    reread: Callable[[UUID], Awaitable[ProvisionView | None]] | None


def _valid_key(key, operation):
    return (type(key) is LifecycleKey and _range(key.binding) and type(key.operation) is str
            and key.operation == operation and _uuid(key.intent_id) and _uuid(key.caller) and _uuid(key.request_ref))


def _matches(origin, key):
    return _origin_ok(origin) and LifecycleKey(
        origin.binding, origin.intent_id, origin.operation, origin.caller, origin.request_ref
    ) == key


def _reconcile(key: LifecycleKey, case: RestartCase) -> RestartCheck:
    origin, snapshot, history, at = case.origin, case.snapshot, case.history, case.as_of
    result = check_restart(origin, snapshot, at)
    if result is RestartCheck.PENDING or origin.lease.binding != key.binding:
        return RestartCheck.PENDING
    if result is RestartCheck.STOP_RECORDED:
        if type(history) is not StopHistory or snapshot.record.stop_intent_id == key.intent_id:
            return RestartCheck.PENDING
        return check_stop_evidence(origin, snapshot, history, at)

    if result not in (RestartCheck.SAME_READY, RestartCheck.SAME_RUNNING, RestartCheck.TTL, RestartCheck.HEARTBEAT):
        return RestartCheck.PENDING
    if type(history) is RenewalHistory:
        if check_renewal_chain(origin, snapshot, history, at) is result:
            return result
    elif type(history) is str and history == "no_renewals":
        if snapshot.record.lease.last_heartbeat_at is None:
            return result
    return RestartCheck.PENDING


class LifecycleService:
    __slots__ = ("_original", "_resolve")

    def __init__(self, resolve: Callable[[UUID], LifecycleSource | None] | None):
        self._original = self._resolve = resolve

    def _open(self, key, mode, kind, deadline=None):
        operation = "provision" if mode == "recover" else mode
        original = self._original
        if not _valid_key(key, operation) or original is None:
            raise ValueError
        intent, now = key.intent_id, 0
        source = read = observe = reread = None

        def tick():
            nonlocal now
            if deadline is not None:
                value = time.monotonic_ns()
                if type(value) is not int or not now <= value < deadline:
                    raise ValueError
                now = value

        def check():
            nonlocal source, read, observe, reread
            tick()
            if self._resolve is not original or self._original is not original:
                raise ValueError
            current = original(intent)
            if self._resolve is not original or self._original is not original or type(current) is not LifecycleSource:
                raise ValueError
            if source is None:
                source, read, observe, reread = current, current.read, current.observe, current.reread
                if not callable(read) or any(f is not None and not callable(f) for f in (observe, reread)):
                    raise ValueError
            elif (source is not current or current.read is not read
                  or current.observe is not observe or current.reread is not reread):
                raise ValueError
            tick()

        request = uuid4()
        if not _uuid(request) or request.version != 4:
            raise ValueError
        check()
        row = read(mode, request)
        check()
        if not (type(row) is LifecycleRead and _uuid(row.read_id) and row.read_id == request
                and _valid_key(row.key, operation) and row.key == key and type(row.data) is kind):
            raise ValueError
        return row, check, observe, reread

    def provision(self, key: LifecycleKey) -> StartCheck:
        try:
            row, check, _, _ = self._open(key, "provision", StartCase)
            case = row.data
            if not _matches(case.origin, key):
                return StartCheck.PENDING
            result = check_start(case.origin, case.snapshot, case.as_of)
            if result is not StartCheck.PENDING:
                check()
            return result
        except Exception:
            return StartCheck.PENDING

    async def recover(self, key: LifecycleKey, deadline_ns: int) -> ProvisionCheck:
        try:
            if type(deadline_ns) is not int:
                return ProvisionCheck.PENDING
            row, check, observe, reread = self._open(key, "recover", RecoveryCase, deadline_ns)
            case = row.data
            if not (_matches(case.origin, key) and type(case.before) is ProvisionView and _uuid(case.before.read_id)
                    and case.before.read_id == row.read_id and _distinct(observe, reread)):
                return ProvisionCheck.PENDING

            async def guarded(reader, query):
                check()
                value = await reader(query)
                check()
                return value

            runtime = ReadOnlyRangeRuntime(lambda query: guarded(observe, query))
            recovery = ProvisionRecovery(runtime, lambda request: guarded(reread, request))
            result = await recovery.check(case.origin, case.container_id, case.before, deadline_ns)
            if result is not ProvisionCheck.PENDING:
                check()
            return result
        except Exception:
            return ProvisionCheck.PENDING

    def renew(self, key: LifecycleKey) -> RenewalCheck:
        """Check the prior transaction even when its lease has since expired."""
        try:
            row, check, _, _ = self._open(key, "renew", RenewalCase)
            case = row.data
            record, proof = case.expected, case.evidence
            if type(proof) is not RenewalEvidence:
                return RenewalCheck.PENDING
            result = verify_renewal_replay(record, proof.commits, proof.visible, case.as_of)
            if result is not RenewalCheck.RECORDED:
                return RenewalCheck.PENDING
            registered = LifecycleKey(
                record.origin.binding, record.intent_id, record.operation, record.caller, record.request_ref
            )
            if registered != key:
                return RenewalCheck.PENDING
            check()
            return result
        except Exception:
            return RenewalCheck.PENDING

    def destroy(self, key: LifecycleKey) -> RestartCheck:
        """Only the original stop intent may match the first recorded stop."""
        try:
            row, check, _, _ = self._open(key, "destroy", RestartCase)
            case = row.data
            if type(case.history) is not StopHistory:
                return RestartCheck.PENDING
            result = check_stop_evidence(case.origin, case.snapshot, case.history, case.as_of)
            if result is not RestartCheck.STOP_RECORDED or case.origin.lease.binding != key.binding:
                return RestartCheck.PENDING
            if case.snapshot.record.stop_intent_id != key.intent_id:
                return RestartCheck.PENDING
            check()
            return result
        except Exception:
            return RestartCheck.PENDING

    def reconcile(self, key: LifecycleKey) -> RestartCheck:
        try:
            row, check, _, _ = self._open(key, "reconcile", RestartCase)
            result = _reconcile(key, row.data)
            if result is not RestartCheck.PENDING:
                check()
            return result
        except Exception:
            return RestartCheck.PENDING
