"""§3.10.2: evaluate one synthetic observation without changing lifecycle state."""

import asyncio
import re
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import Enum
from typing import Protocol
from uuid import UUID, uuid4


class Observation(Enum):
    MATCH = "match"
    ABSENT = "absent"
    CONFLICT = "conflict"
    PENDING = "pending"


@dataclass(frozen=True, slots=True, repr=False)
class RuntimeBinding:
    session_id: str
    sandbox_id: str
    sandbox_kind: str
    student_id: str
    scenario_id: str
    scenario_version: int
    generation: UUID


@dataclass(frozen=True, slots=True, repr=False)
class ObservationQuery:
    request_id: UUID
    container_id: str


@dataclass(frozen=True, slots=True, repr=False)
class ObservationSample:
    request_id: UUID
    container_id: str
    observed_ns: int
    finding: str
    binding: RuntimeBinding | None


class RangeRuntime(Protocol):
    async def observe(self, expected: RuntimeBinding, container_id: str, deadline_ns: int) -> Observation: ...


def _identifier(value: str, prefix: str) -> bool:
    return type(value) is str and re.fullmatch(prefix + "_[0-7][0-9A-HJKMNP-TV-Z]{25}", value) is not None


def _valid_uuid(value: UUID) -> bool:
    return type(value) is UUID and type(value.int) is int and 0 < value.int < 2**128


def _valid(binding: RuntimeBinding | None) -> bool:
    return (
        type(binding) is RuntimeBinding
        and _identifier(binding.session_id, "ses")
        and _identifier(binding.sandbox_id, "sbn")
        and _identifier(binding.student_id, "usr")
        and _identifier(binding.scenario_id, "scn")
        and type(binding.sandbox_kind) is str and binding.sandbox_kind in ("range", "code_exec")
        and type(binding.scenario_version) is int and 1 <= binding.scenario_version <= 2147483647
        and _valid_uuid(binding.generation)
    )


async def _read_once(reader, query, start_ns: int, deadline_ns: int):
    """Keep caller cancellation distinct from this read's own timeout."""
    task = asyncio.current_task()
    if task is None:
        return None, start_ns
    baseline = task.cancelling()
    cancelled = False
    try:
        if baseline:
            # Deliver pending cancellation before the reader can swallow it.
            # An already handled request also counts, but will not interrupt sleep.
            await asyncio.sleep(0)
            now = time.monotonic_ns()
            if type(now) is not int or not start_ns <= now < deadline_ns:
                return None, start_ns
            start_ns = now
        async with asyncio.timeout((deadline_ns - start_ns) / 1_000_000_000) as timer:
            result = await reader(query)
        if timer.expired():
            result = None
    except asyncio.CancelledError:
        cancelled = True
    except Exception:
        result = None
    # Cleanup can suppress cancellation or attach private details. Raise a fresh
    # exception outside the handler, after timeout teardown restores the count.
    if cancelled or task.cancelling() > baseline:
        raise asyncio.CancelledError()
    return result, start_ns


class ReadOnlyRangeRuntime:
    """Only the trusted assembly supplies the reader. Each query omits expected ownership."""

    __slots__ = ("_read",)

    def __init__(self, trusted_read: Callable[[ObservationQuery], Awaitable[ObservationSample | None]] | None):
        self._read = trusted_read

    async def observe(self, expected: RuntimeBinding, container_id: str, deadline_ns: int) -> Observation:
        try:
            if (
                self._read is None or not _valid(expected)
                or type(container_id) is not str or not container_id
                or not container_id.isprintable() or any(c.isspace() for c in container_id)
                or type(deadline_ns) is not int or deadline_ns < 0
            ):
                return Observation.PENDING

            request_id = uuid4()
            if not _valid_uuid(request_id):
                return Observation.PENDING
            query = ObservationQuery(request_id, container_id)
            start = time.monotonic_ns()
            if type(start) is not int or not 0 <= start < deadline_ns:
                return Observation.PENDING
            sample, start = await _read_once(self._read, query, start, deadline_ns)
            checked = time.monotonic_ns()
            if (
                type(sample) is not ObservationSample
                or not _valid_uuid(sample.request_id) or sample.request_id != request_id
                or type(sample.container_id) is not str or sample.container_id != container_id
                or type(sample.observed_ns) is not int or type(checked) is not int
                or not start <= sample.observed_ns <= checked < deadline_ns
                or type(sample.finding) is not str
            ):
                return Observation.PENDING

            if sample.finding == "absent" and sample.binding is None:
                return Observation.ABSENT
            if sample.finding == "present" and _valid(sample.binding):
                return Observation.MATCH if sample.binding == expected else Observation.CONFLICT
            return Observation.PENDING
        except asyncio.CancelledError:
            raise
        except Exception:
            # A failed observation reveals no reader data and proves no absence.
            return Observation.PENDING
