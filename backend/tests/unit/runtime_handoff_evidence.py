"""R-064 synthetic durable effects of one confirmed range loss and worker rescans."""

from dataclasses import dataclass, fields
from enum import Enum, auto

@dataclass(frozen=True)
class Loss:
    binding: tuple  # session, sandbox, generation, student, loss intent
    locked: tuple
    lost_at: int
    transaction: str
    writes: tuple
    grade: tuple  # empty or original (session, evaluation, score)

@dataclass(frozen=True)
class Scan:
    binding: tuple
    transaction: str
    at: int
    observed: str
    before: tuple
    after: tuple
    other_key: str
    writes: tuple
    grade: tuple
    disposition: str

def _typed(record, kind):
    return type(record) is kind and all(type(getattr(record, f.name, None)) is f.type for f in fields(kind))

def _task(session, student):
    # The only newly queued task in this fixture. Input projected to its sole session field.
    return ("tsk_01ARZ3NDEKTSV4RRFFQ69G5FAV", session, student, "evaluator", "agent_run",
            "sandbox-lost-evaluation:" + session, session, 5, 2, 30, "queued", 0)

def _task_matches(task, template):
    allowed = {"queued": range(3), "cancelled": range(4), "running": range(1, 4),
               "succeeded": range(1, 4), "failed": range(1, 4)}
    return (len(task) == len(template) and all(type(v) is type(t) for v, t in zip(task, template))
            and task[:-2] == template[:-2] and task[-1] in allowed.get(task[-2], ()))

class Handoff(Enum):
    PRIOR_END = auto()
    NOT_COMMITTED = auto()
    PENDING = auto()
    HANDED = auto()


def _plain_fields(record):
    return (all(type(v) is str for v in record.binding)
            and all(type(v) is str or type(v) is int for v in record.grade)
            and all(type(row) is tuple and all(type(v) is str or type(v) is int for v in row)
                    for row in record.writes))


def matches_handoff(loss, scans):
    progress = handoff_progress(loss, scans)
    return progress is not None and progress[0] is not Handoff.PRIOR_END


def matches_prior_end(loss, scans):
    return handoff_progress(loss, scans) == (Handoff.PRIOR_END, None)


def handoff_progress(loss, scans) -> tuple[Handoff, int | None] | None:
    """Invalid evidence yields None. The first committed abort uses a one-based scan index."""
    if not _typed(loss, Loss) or type(scans) is not tuple:
        return None
    if not _plain_fields(loss) or len(loss.binding) != 5 or not all(loss.binding):
        return None
    sid, box, generation, student, intent = loss.binding
    if (len(loss.locked) != 3 or not all(type(v) is str for v in loss.locked)
            or loss.locked[:2] not in (("ready", "provisioning"), ("running", "active"))):
        return None
    if loss.lost_at <= 0 or not loss.transaction:
        return None
    # This fixture uses integer scores only. Production also supports decimals and NULL.
    grade = loss.grade
    if grade and not (len(grade) == 3 and grade[0] == sid and type(grade[1]) is str
                      and grade[1] and type(grade[2]) is int and 0 <= grade[2] <= 100):
        return None
    race = loss.locked[2]
    if race in ("already_ended", "already_stopping"):
        return (Handoff.PRIOR_END, None) if not loss.writes and not scans else None
    if race != "missing_no_race":
        return None
    if not loss.writes:
        return (Handoff.NOT_COMMITTED, None) if not scans else None
    tx = loss.transaction
    if loss.writes != ((tx, "sm", "sandbox_lost", generation, intent),
                       (tx, "sm", "failed", box, "SANDBOX_NOT_FOUND"),
                       (tx, "sm", "sandbox.failed", box, intent)):
        return None
    seen, handed, current, last = {tx}, None, None, loss.lost_at
    template = _task(sid, student)
    for index, s in enumerate(scans, 1):
        if not _typed(s, Scan) or not _plain_fields(s) or s.binding != loss.binding or s.at < last:
            return None
        tx = s.transaction
        if not tx or tx in seen or s.grade != grade or s.other_key not in ("busy", "clear"):
            return None
        if s.grade and type(s.grade[-1]) is not int:
            return None
        seen.add(tx)
        last = s.at
        if any(t and not _task_matches(t, template) for t in (s.before, s.after)):
            return None
        if current is not None and s.before != current:
            return None
        current = s.after
        if s.observed == "rolled_back":
            if s.writes or s.before != s.after or s.disposition != "rescan":
                return None
            continue
        if s.observed != "verified_commit":
            return None
        abort = ((tx, "worker", "aborted", sid, intent, "sandbox_failed", loss.lost_at),
                 (tx, "worker", "sealed", sid), (tx, "worker", "session.aborted", sid))
        expected = () if handed else abort
        if grade:
            disposition = "evaluated"
        elif s.before:
            status = s.before[-2]
            disposition = ("recheck" if status == "succeeded" else
                           "pending" if status in ("failed", "cancelled") else "reuse")
        elif s.other_key == "busy":
            disposition = "wait"
            if not s.writes:
                expected = ()
        else:
            disposition = "queued"
            expected += ((tx, "dispatcher", "enqueue", template[0]),
                         (tx, "worker", "task.queued", template[0]))
        if s.writes != expected or s.disposition != disposition:
            return None
        if s.after != (template if disposition == "queued" else s.before):
            return None
        if not handed and expected and type(s.writes[0][-1]) is not int:
            return None
        if handed is None and expected:
            handed = index
    return (Handoff.PENDING, None) if handed is None else (Handoff.HANDED, handed)
