"""§3.10.8: offline range startup checks. No result authorizes execution."""
from dataclasses import dataclass
from enum import Enum
from uuid import UUID

from .lease import _range
from .recovery import _uuid
from .runtime import RuntimeBinding


class StartCheck(Enum):
    PENDING = "pending"
    WAITING = "waiting"
    TIMED_OUT = "timed_out"
    READY_RECORDED = "ready_recorded"
    TIMEOUT_RECORDED = "timeout_recorded"


@dataclass(frozen=True, slots=True, repr=False)
class StartOrigin:
    binding: RuntimeBinding
    intent_id: UUID
    operation: str
    caller: UUID
    request_ref: UUID
    registered_at: int
    start_timeout_seconds: int


@dataclass(frozen=True, slots=True, repr=False)
class StartRecord:
    origin: StartOrigin
    status: str
    state: str
    result: str | None
    decided_at: int | None
    committed_at: int
    tx: UUID


@dataclass(frozen=True, slots=True, repr=False)
class StartSnapshot:
    record: StartRecord
    visible: StartRecord
    writer: UUID
    reader: UUID
    observed_at: int
    stop_intent_id: UUID | None


def _origin_ok(origin: StartOrigin) -> bool:
    return (
        type(origin) is StartOrigin and _range(origin.binding)
        and _uuid(origin.intent_id) and _uuid(origin.caller) and _uuid(origin.request_ref)
        and type(origin.operation) is str and origin.operation == "provision"
        and type(origin.registered_at) is int and origin.registered_at >= 0
        and type(origin.start_timeout_seconds) is int and 1 <= origin.start_timeout_seconds <= 600
    )


def _record_ok(record: StartRecord) -> bool:
    return (
        type(record) is StartRecord and _origin_ok(record.origin)
        and type(record.status) is str and type(record.state) is str
        and (record.result is None or type(record.result) is str)
        and (record.decided_at is None or type(record.decided_at) is int)
        and type(record.committed_at) is int and _uuid(record.tx)
    )


def check_start(expected: StartOrigin, snapshot: StartSnapshot | None, as_of: int) -> StartCheck:
    """The caller independently verifies provenance, authorization and commit visibility."""
    try:
        if not (
            type(snapshot) is StartSnapshot and snapshot.stop_intent_id is None
            and type(as_of) is int and type(snapshot.observed_at) is int
            and _uuid(snapshot.writer) and _uuid(snapshot.reader) and snapshot.writer != snapshot.reader
            and _origin_ok(expected) and _record_ok(snapshot.record) and _record_ok(snapshot.visible)
        ):
            return StartCheck.PENDING

        record = snapshot.record
        if not (
            expected == record.origin and record == snapshot.visible
            and expected.registered_at <= record.committed_at <= snapshot.observed_at <= as_of
        ):
            return StartCheck.PENDING

        deadline = expected.registered_at + expected.start_timeout_seconds * 1_000_000
        if record.status == "completed":
            # A late commit or read cannot change the original decision.
            decision = record.decided_at
            if decision is None or not expected.registered_at <= decision <= record.committed_at:
                return StartCheck.PENDING
            if decision < deadline and record.state == "ready" and record.result == "ready":
                return StartCheck.READY_RECORDED
            if decision >= deadline and record.state == "failed" and record.result == "SANDBOX_START_TIMEOUT":
                return StartCheck.TIMEOUT_RECORDED
            return StartCheck.PENDING

        if (
            record.status in ("registered", "claimed") and record.state == "provisioning"
            and record.result is None and record.decided_at is None and snapshot.observed_at == as_of
        ):
            return StartCheck.WAITING if as_of < deadline else StartCheck.TIMED_OUT
        return StartCheck.PENDING
    except Exception:
        return StartCheck.PENDING
