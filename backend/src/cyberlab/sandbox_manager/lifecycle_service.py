"""§3.10.20: read-only lifecycle review, without execution or replay authority."""
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from uuid import UUID, uuid4

from .lease import _range
from .provision_recovery import ProvisionCheck, ProvisionRecovery, ProvisionView
from .recovery import _uuid
from .runtime import ObservationQuery, ObservationSample, ReadOnlyRangeRuntime, RuntimeBinding
from .startup import StartCheck, StartOrigin, StartSnapshot, _origin_ok, check_start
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
class LifecycleRead:
    read_id: UUID
    key: LifecycleKey
    data: StartCase | RecoveryCase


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
