"""§3.10.1 synthetic cleanup of one HTTP proof and preparation, excluding nonce cleanup."""

from dataclasses import dataclass, fields, replace

from runtime_activation_recovery import matches_expiry_closure


@dataclass(frozen=True)
class Retention:
    at: int
    binding: tuple
    history: tuple
    retained: tuple  # fixed ticket consumption and ledger markers
    action: tuple
    remaining: tuple
    usable: bool


def _messages(rows):
    """One prepare, one commit and one result, in operation order."""
    return (type(rows) is tuple and len(rows) == 3 and all(
        type(row) is tuple and len(row) == 3 and type(row[0]) is str and row[0] == op
        and type(row[1]) is str and row[1].strip() and type(row[2]) is int
        for row, op in zip(rows, ("prepare", "commit", "result"))
    ) and len({row[1] for row in rows}) == 3)


def matches_retention(binding, pending, original, deadline, lookup, closed, expected, messages, snapshots):
    """Check independently planned (operation, nonce label, signed_at) observations.

    No signature or protocol data is projected into the four business facts.
    Ordered deletion observations may share a second. The first snapshot is
    taken after closure, before cleanup. No specific cleanup schedule is assumed.
    """
    if not matches_expiry_closure(binding, pending, original, deadline, lookup, closed):
        return False
    if not _messages(expected) or not _messages(messages) or messages != expected:
        return False
    prepare, commit, result = messages
    if (abs(prepare[2] - pending.prepared_at) > 30
            or commit[1:] != (pending.nonce, pending.signed_at)
            or result[1] != lookup.nonce or abs(result[2] - lookup.checked_at) > 30):
        return False
    cutoff = max(deadline, *(row[2] + 30 for row in messages))
    if type(snapshots) is not tuple or len(snapshots) != 3:
        return False
    proof = ("proof", pending.reference)
    preparation = ("preparation", pending.request)
    stages = (((), (proof, preparation)), (proof, (preparation,)), (preparation, ()))
    previous = closed.history_at
    for sample, (action, remaining) in zip(snapshots, stages):
        if (type(sample) is not Retention or sample.usable is not False
                or any(type(getattr(sample, f.name)) is not f.type for f in fields(sample))
                or sample.at < previous or (action and sample.at <= cutoff)):
            return False
        if (not all(type(v) is str for v in sample.action + sample.retained)
                or any(type(r) is not tuple or not all(type(v) is str for v in r) for r in sample.remaining)
                or sample.action != action or sample.remaining != remaining
                or sample.retained != ("ticket_spent", "ledger_unchanged")):
            return False
        projection = replace(closed, history_at=sample.at, history_binding=sample.binding,
                             history=sample.history)
        if not matches_expiry_closure(binding, pending, original, deadline, lookup, projection):
            return False
        previous = sample.at
    return True


def matches_repeated_retention(binding, pending, original, deadline, lookups, closed,
                               expected, messages, snapshots, limits):
    """Check multiple result messages before the same unsent response expires.

    Each limit is (nonce, nonce_commit, checked_at, lease_end, grace_end).
    All projections must accept the same deletion times, so the longest
    signed window wins even when its lookup was not the final one.
    """
    if (type(lookups) is not tuple or len(lookups) < 2
            or type(limits) is not tuple or len(limits) != len(lookups)
            or type(expected) is not tuple or type(messages) is not tuple
            or len(expected) != len(messages) or len(messages) != len(lookups) + 2):
        return False
    commits = set()
    previous = None
    for i, (lookup, limit) in enumerate(zip(lookups, limits), 2):
        plan = expected[:2] + (expected[i],)
        actual = messages[:2] + (messages[i],)
        if not matches_retention(binding, pending, original, deadline, lookup, closed, plan, actual, snapshots):
            return False
        if (type(limit) is not tuple or len(limit) != 5
                or type(limit[0]) is not str or type(limit[1]) is not str
                or not all(type(t) is int for t in limit[2:])
                or limit[:3] != (lookup.nonce, lookup.nonce_commit, lookup.checked_at)
                or lookup.checked_at >= min(limit[3], limit[4])
                or lookup.nonce_commit in commits
                or (previous is not None and lookup.checked_at < previous)):
            return False
        commits.add(lookup.nonce_commit)
        previous = lookup.checked_at
    return len({row[1] for row in messages}) == len(messages)
