"""§3.10.1 synthetic replay checks for one independently committed nonce."""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Replay:
    step: tuple
    reservation: tuple
    retained: bool
    trace: tuple
    writes: tuple = ()
    sends: tuple = ()


def _label(value):
    return type(value) is str and bool(value.strip())


def _reservation(row):
    return (type(row) is tuple and len(row) == 5 and all(_label(v) for v in row[:3])
            and row[0] == "range_proxy" and all(type(t) is int for t in row[3:])
            and abs(row[3] - row[4]) <= 30)


def _step(row):
    return (type(row) is tuple and len(row) == 4 and _label(row[0])
            and type(row[1]) is int and row[1] >= 0
            and type(row[2]) is int and _label(row[3]))


def matches_restart_replay(original, expected, observations):
    """Original caller, nonce, commit label, signed_at and accepted_at.

    Independent steps specify replica, boot number, observation second and
    condition. Each probe attempts the original signed request. The reservation
    identifies the probe even after cleanup. No new business effects are allowed.
    """
    if (not _reservation(original) or type(expected) is not tuple or not expected
            or type(observations) is not tuple or len(expected) != len(observations)):
        return False
    deadline = original[3] + 30
    previous = original[4]
    retained, closed = True, False
    boots = {}
    for step, row in zip(expected, observations):
        if (not _step(step) or type(row) is not Replay
                or any(type(getattr(row, f.name)) is not f.type for f in fields(row))
                or not _step(row.step) or row.step != step or not _reservation(row.reservation)
                or row.reservation != original or row.writes or row.sends
                or not all(_label(value) for value in row.trace)):
            return False
        replica, boot, now, condition = step
        if boot < boots.get(replica, 0) or (not retained and row.retained):
            return False
        boots[replica] = boot
        if condition in ("clock_unknown", "window_unknown"):
            if row.retained != retained or row.trace != ("disabled", "denied"):
                return False
            continue
        if now < previous or (now <= deadline and not row.retained):
            return False
        previous, retained = now, row.retained
        if condition == "unrecoverable":
            closed = True
        elif condition != "verified":
            return False
        if closed:
            trace = ("closed", "pending_denied", "denied")
        else:
            trace = ("SM_NONCE_REPLAY",) if now <= deadline else ("SM_TIMESTAMP_SKEW",)
        if row.trace != trace:
            return False
    return True
