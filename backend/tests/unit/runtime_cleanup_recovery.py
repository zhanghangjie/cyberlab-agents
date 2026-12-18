"""Synthetic HTTP cleanup overlapping rollback, §2.4.5 and §3.10.1."""

from dataclasses import dataclass, fields, replace

from runtime_cutover_evidence import matches_cutover
from runtime_retention_evidence import Retention, matches_retention


@dataclass(frozen=True)
class Observation:
    actor: str
    step: str
    request: str
    rollback_end: int
    snapshot: Retention
    channel: str = "closed"


def matches_cleanup_recovery(binding, pending, target, deadline, lookup, closed, plan, messages,
                             rollback, expected_end, observations):
    """The original request is independently associated with this rollback window.

    One cleaner commits proof deletion but loses confirmation. Two independent
    reads of cleanup state establish what remains. The competing cleaner removes
    the preparation. Neither read queries an expired protocol result.
    """
    if (not matches_cutover(rollback) or rollback.outcome != "rollback_closed"
            or type(expected_end) is not int or rollback.rollback_window_end != expected_end):
        return False
    steps = (("a", "start"), ("b", "compete"), ("a", "interrupted"),
             ("reader1", "committed"), ("reader2", "committed"),
             ("b", "finish"), ("reader1", "committed"), ("reader2", "committed"))
    if type(observations) is not tuple or len(observations) != len(steps):
        return False
    for obs, (actor, step) in zip(observations, steps):
        if (type(obs) is not Observation
                or any(type(getattr(obs, f.name)) is not f.type for f in fields(obs))
                or obs.actor != actor or obs.step != step or obs.channel != "closed"
                or obs.rollback_end != expected_end):
            return False
    rows = tuple(obs.snapshot for obs in observations)

    def valid(before, proof, preparation):
        return matches_retention(binding, pending, target, deadline, lookup, closed,
                                 plan, messages, (before, proof, preparation))

    start, compete, interrupted, read1, read2, finish, final1, final2 = rows
    if not valid(start, interrupted, finish) or any(o.request != pending.request for o in observations):
        return False
    when = dict(rollback.timeline)
    if (not valid(compete, interrupted, finish)
            or when["close_and_stop_claims"] < lookup.checked_at
            or not when["close_and_stop_claims"] <= start.at <= when["invalidate"]
            or compete.at != expected_end or interrupted.at <= expected_end
            or rollback.replay_preserved_until <= max(deadline, *(m[2] + 30 for m in messages))):
        return False
    if (any(type(row.at) is not int for row in rows)
            or any(a.at > b.at for a, b in zip(rows, rows[1:]))
            or len({id(row) for row in rows}) != len(rows)):
        return False
    for row in (read1, read2, final1, final2):
        if type(row.action) is not tuple or row.action:
            return False
        if row is read1 or row is read2:
            if not valid(start, replace(row, action=interrupted.action), finish):
                return False
        elif not valid(start, interrupted, replace(row, action=finish.action)):
            return False
    return True


@dataclass(frozen=True)
class CleanupAttempt:
    request: str
    transaction: str
    at: int
    attempted: tuple
    outcome: str
    trace: tuple


def matches_atomic_cleanup(binding, pending, target, deadline, lookup, closed, plan, messages,
                           rollback, expected_end, start, attempt, reads, expected):
    """One synthetic proof-then-preparation attempt, no other writes during the reads.

    Unknown matches only a closed, write-free response to uncertainty. Neither
    the proposed deletes nor an empty read establish a transaction outcome.
    """
    from runtime_activation_recovery import matches_expiry_closure
    from runtime_retention_evidence import _messages

    if (not matches_cutover(rollback) or rollback.outcome != "rollback_closed"
            or type(expected_end) is not int or rollback.rollback_window_end != expected_end
            or not matches_expiry_closure(binding, pending, target, deadline, lookup, closed)
            or not _messages(plan) or not _messages(messages) or plan != messages):
        return False
    if (abs(messages[0][2] - pending.prepared_at) > 30
            or messages[1][1:] != (pending.nonce, pending.signed_at)
            or messages[2][1] != lookup.nonce or abs(messages[2][2] - lookup.checked_at) > 30):
        return False
    cutoff = max(deadline, expected_end, *(row[2] + 30 for row in messages))
    original = (("proof", pending.reference), ("preparation", pending.request))

    def items(rows):
        return type(rows) is tuple and all(
            type(row) is tuple and all(type(x) is str for x in row) for row in rows)

    if (type(expected) is not str or expected not in ("aborted", "committed", "unknown")
            or type(attempt) is not CleanupAttempt or type(reads) is not tuple or len(reads) != 2
            or any(type(getattr(attempt, f.name)) is not f.type for f in fields(attempt))
            or attempt.request != pending.request or attempt.outcome != expected
            or not attempt.transaction.strip() or attempt.transaction in (
                pending.transaction, pending.nonce_commit, lookup.nonce_commit)
            or not items(attempt.attempted) or attempt.attempted != original
            or not all(type(x) is str for x in attempt.trace)
            or attempt.trace != ("interrupted", "closed", "writes_stopped", "pending_denied")
            or not cutoff < attempt.at or rollback.replay_preserved_until <= cutoff):
        return False
    when = dict(rollback.timeline)
    previous = closed.history_at
    seen = set()
    for actor, obs in zip(("a", "reader1", "reader2"), (start,) + reads):
        if obs is None and actor != "a" and expected == "unknown":
            continue
        if (type(obs) is not Observation or any(type(getattr(obs, f.name)) is not f.type for f in fields(obs))
                or obs.actor != actor or obs.channel != "closed" or obs.request != pending.request
                or obs.rollback_end != expected_end or obs.step != ("start" if actor == "a" else "committed")):
            return False
        row = obs.snapshot
        if (id(row) in seen or any(type(getattr(row, f.name)) is not f.type for f in fields(row))
                or row.at < previous or row.usable or row.action or not items(row.remaining)
                or not all(type(x) is str for x in row.retained)
                or row.retained != ("ticket_spent", "ledger_unchanged")
                or not matches_expiry_closure(binding, pending, target, deadline, lookup,
                                              replace(closed, history_at=row.at, history_binding=row.binding,
                                                      history=row.history))):
            return False
        seen.add(id(row))
        previous = row.at
        if actor == "a":
            if (row.remaining != original or not lookup.checked_at <= when["close_and_stop_claims"]
                    <= row.at <= when["invalidate"]):
                return False
        elif (row.at < attempt.at or row.remaining not in (original, ())
              or (expected != "unknown" and row.remaining != (() if expected == "committed" else original))):
            return False
    return True
