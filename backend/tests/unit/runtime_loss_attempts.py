"""§5.7.2 R-065 synthetic, ordered history for one newly enqueued loss evaluation."""

from dataclasses import dataclass, fields

from runtime_handoff_evidence import Handoff, _task, _task_matches, handoff_progress


@dataclass(frozen=True, slots=True, repr=False)
class Recovery:
    claim_tx: str
    task: tuple
    fenced_at: int
    reader: str
    observed_at: int
    result: str
    retry_at: int | None  # independently established retry boundary, if available


@dataclass(frozen=True, slots=True, repr=False)
class Attempt:
    tx: str
    actor: str  # execution identity, not a process name
    at: int  # verified lock-time instant, microseconds, start or ordinary result effective time
    action: str
    before: tuple
    after: tuple
    event: tuple  # committed (transaction, event type, task id), empty for no effect
    eligible: bool  # verified lock-time claim eligibility
    recovery: Recovery | None = None


def _typed(record, kind, optional, allowed):
    if type(record) is not kind:
        return False
    for f in fields(kind):
        value = getattr(record, f.name, ...)
        if f.name == optional:
            if value is not None and type(value) is not allowed:
                return False
        elif type(value) is not f.type:
            return False
    return True


def _backoff_us(count):
    return (1_000_000, 3_000_000)[count - 1]


def _recovery_ok(step, claim, template, last):
    view = step.recovery
    return (
        _typed(view, Recovery, "retry_at", int)
        and _task_matches(view.task, template) and view.task == step.before
        and view.claim_tx == claim.tx and view.reader and view.reader != claim.actor
        and claim.actor != step.actor and last <= view.fenced_at <= view.observed_at <= step.at
        and view.result in ("failed_without_grade", "unknown", "evaluated")
        and (view.retry_at is None or (
            view.result == "failed_without_grade" and step.before[-1] < 3
            # Failure cannot predate the claim. This floor never supplies a missing deadline.
            and view.retry_at >= claim.at + _backoff_us(step.before[-1])
        ))
    )


def _valid_step(step, current, template):
    return (
        _typed(step, Attempt, "recovery", Recovery) and step.tx and step.actor
        and _task_matches(step.before, template) and step.before == current
        and _task_matches(step.after, template)
        and all(type(v) is str for v in step.event)
        and step.eligible == (step.action in ("claim", "rollback"))
        and (step.recovery is None) == (step.action != "restart")
    )


def matches_attempts(loss, scans, steps):
    """Check a complete synthetic prefix, never authorize an action or infer a grade.

    The source independently verifies completeness, serial order (including ties),
    times, actor identities, eligibility, fencing, recovery facts and deadlines.
    Scans end before dispatch. A final isolated observation permits no further action.
    """
    progress = handoff_progress(loss, scans)
    if not progress or progress[0] is not Handoff.HANDED or type(steps) is not tuple or not steps:
        return False
    if sum(s.disposition == "queued" for s in scans) != 1:
        return False
    template = _task(loss.binding[0], loss.binding[3])
    current = scans[-1].after
    if current != template:
        return False
    last = scans[-1].at
    seen = {loss.transaction, *(s.transaction for s in scans)}
    retry_at = last
    claim = None
    for index, step in enumerate(steps):
        if not _valid_step(step, current, template) or step.tx in seen or step.at < last:
            return False
        seen.add(step.tx)
        status, count = current[-2:]
        if status not in ("queued", "running"):
            return False
        action = step.action
        if action in ("claim", "rollback"):
            if status != "queued" or retry_at is None or step.at < retry_at:
                return False
            if action == "rollback":
                if step.after != current or step.event:
                    return False
                last = step.at
                continue
            claim = step
            target, count = "running", count + 1
        elif action == "cancel":
            target = "cancelled"
        elif status != "running" or claim is None:
            return False
        elif action == "restart":
            if not _recovery_ok(step, claim, template, last):
                return False
            if step.recovery.result != "failed_without_grade":
                return index == len(steps) - 1 and not step.event and step.after == current
            target = "queued" if count < 3 else "failed"
            retry_at = step.recovery.retry_at
        elif action == "isolate":
            # Inability to prove fencing or determine the outcome is not a failure.
            return index == len(steps) - 1 and not step.event and step.after == current
        elif action == "timeout":
            if step.at < claim.at + template[9] * 1_000_000:
                return False
            target = "failed"
        elif step.actor != claim.actor or step.at >= claim.at + template[9] * 1_000_000:
            return False
        elif action == "failure":
            target = "queued" if count < 3 else "failed"
            if count < 3:
                retry_at = step.at + _backoff_us(count)
        elif action == "success":
            target = "succeeded"
        else:
            return False
        if step.after[-2:] != (target, count) or step.event != (step.tx, "task." + target, template[0]):
            return False
        current, last = step.after, step.at
    return True
