"""R-064 synthetic durable effects of one confirmed range loss and worker rescans."""

from dataclasses import dataclass, fields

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
    return type(record) is kind and all(type(getattr(record, f.name)) is f.type for f in fields(kind))

def _task(session, student):
    # The only newly queued task in this fixture. Input projected to its sole session field.
    return ("tsk_01ARZ3NDEKTSV4RRFFQ69G5FAV", session, student, "evaluator", "agent_run",
            "sandbox-lost-evaluation:" + session, session, 5, 2, 30, "queued", 0)

def _task_matches(task, template):
    allowed = {"queued": range(3), "cancelled": range(4), "running": range(1, 4),
               "succeeded": range(1, 4), "failed": range(1, 4)}
    return (len(task) == len(template) and all(type(v) is type(t) for v, t in zip(task, template))
            and task[:-2] == template[:-2] and task[-1] in allowed.get(task[-2], ()))

def matches_handoff(loss, scans):
    if not _typed(loss, Loss) or type(scans) is not tuple:
        return False
    if len(loss.binding) != 5 or not all(type(v) is str and v for v in loss.binding):
        return False
    sid, box, generation, student, intent = loss.binding
    if loss.locked not in (("ready", "provisioning", "missing_no_race"),
                           ("running", "active", "missing_no_race")):
        return False
    if loss.lost_at <= 0 or not loss.transaction:
        return False
    # This fixture uses integer scores only. Production also supports decimals and NULL.
    grade = loss.grade
    if grade and not (len(grade) == 3 and grade[0] == sid and type(grade[1]) is str
                      and grade[1] and type(grade[2]) is int and 0 <= grade[2] <= 100):
        return False
    if not loss.writes:
        return not scans
    tx = loss.transaction
    if loss.writes != ((tx, "sm", "sandbox_lost", generation, intent),
                       (tx, "sm", "failed", box, "SANDBOX_NOT_FOUND"),
                       (tx, "sm", "sandbox.failed", box, intent)):
        return False
    seen, handed, current, last = {tx}, False, None, loss.lost_at
    template = _task(sid, student)
    for s in scans:
        if not _typed(s, Scan) or s.binding != loss.binding or s.at < last:
            return False
        tx = s.transaction
        if not tx or tx in seen or s.grade != grade or s.other_key not in ("busy", "clear"):
            return False
        if s.grade and type(s.grade[-1]) is not int:
            return False
        seen.add(tx)
        last = s.at
        if current is not None and s.before != current:
            return False
        if any(t and not _task_matches(t, template) for t in (s.before, s.after)):
            return False
        current = s.after
        if s.observed == "rolled_back":
            if s.writes or s.before != s.after or s.disposition != "rescan":
                return False
            continue
        if s.observed != "verified_commit":
            return False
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
            return False
        if s.after != (template if disposition == "queued" else s.before):
            return False
        if not handed and expected and type(s.writes[0][-1]) is not int:
            return False
        handed |= bool(expected)
    return True
