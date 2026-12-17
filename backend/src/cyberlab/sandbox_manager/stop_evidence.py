"""§3.10.13: verify that later observations preserve the first stop commit."""
from dataclasses import dataclass

from .restart_evidence import (
    RestartCheck, RestartOrigin, RestartRecord, RestartSnapshot, check_restart,
)


@dataclass(frozen=True, slots=True, repr=False)
class StopHistory:
    commits: tuple[RestartSnapshot, ...]
    rereads: tuple[RestartSnapshot, ...]


def _distinct_stop_records(items: tuple[RestartSnapshot, ...]) -> bool:
    # Keep every record alive through items. Equal values are required, aliases forbidden.
    seen: set[int] = set()
    for item in items:
        if type(item) is not RestartSnapshot:
            return False
        for row in (item.record, item.visible):
            if type(row) is not RestartRecord or row.lease is not None or row.session_status is not None:
                return False
            if id(row) in seen:
                return False
            seen.add(id(row))
    return True


def check_stop_evidence(
    expected: RestartOrigin,
    snapshot: RestartSnapshot | None,
    history: StopHistory | None,
    as_of: int,
) -> RestartCheck:
    """The source verifies legality, completeness and ordering even at equal times."""
    try:
        if not (
            type(history) is StopHistory and type(snapshot) is RestartSnapshot
            and type(history.commits) is tuple and len(history.commits) == 1
            and type(history.rereads) is tuple and type(as_of) is int
        ):
            return RestartCheck.PENDING

        first = history.commits[0]
        items = (first, *history.rereads, snapshot)
        if not _distinct_stop_records(items):
            return RestartCheck.PENDING

        previous = 0
        for item in items:
            if check_restart(expected, item, item.observed_at) is not RestartCheck.STOP_RECORDED:
                return RestartCheck.PENDING
            if item.observed_at < previous or item.writer != first.writer or item.record != first.record:
                return RestartCheck.PENDING
            previous = item.observed_at
        if snapshot.observed_at != as_of:
            return RestartCheck.PENDING
        return RestartCheck.STOP_RECORDED
    except Exception:
        return RestartCheck.PENDING
