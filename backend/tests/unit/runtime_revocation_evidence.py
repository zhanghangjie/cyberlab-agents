"""Single synthetic account and membership. No database access or credential values."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Snapshot:
    account: str
    member: str
    account_allowed: bool
    member_allowed: bool


@dataclass(frozen=True)
class Change:
    scope: str
    writer_tx: str
    version_tx: str
    before: Snapshot
    after: Snapshot


def _label(value):
    return type(value) is str and bool(value.strip())


def _snapshot(value):
    return (type(value) is Snapshot and _label(value.account) and _label(value.member)
            and type(value.account_allowed) is bool and type(value.member_allowed) is bool)


def matches_revocation(initial, changes, issued, locked, rechecked,
                       wait_started, lock_acquired, checked_at, expires_at):
    """Match a complete observed history against a candidate successful access.

    Times are synthetic ordered observation ticks. The event lock and fresh
    query have separate ticks even if physical clock readings coincide.
    """
    if type(changes) is not tuple or not all(
        _snapshot(value) for value in (initial, issued, locked, rechecked)
    ):
        return False
    times = (wait_started, lock_acquired, checked_at, expires_at)
    if not all(type(t) is int for t in times):
        return False
    if not 0 <= wait_started <= lock_acquired < checked_at < expires_at:
        return False

    return (rechecked.account_allowed and rechecked.member_allowed
            and issued == locked == rechecked and _matches_chain(initial, changes, rechecked))


def _matches_chain(initial, changes, rechecked):
    seen = {"account": {initial.account}, "member": {initial.member}}
    current = initial
    for change in changes:
        if (type(change) is not Change or not _label(change.scope) or change.scope not in seen
                or not _label(change.writer_tx) or not _label(change.version_tx)
                or change.writer_tx != change.version_tx
                or not _snapshot(change.before) or not _snapshot(change.after)
                or change.before != current):
            return False
        other = "member" if change.scope == "account" else "account"
        if (getattr(change.after, other) != getattr(current, other)
                or getattr(change.after, other + "_allowed") != getattr(current, other + "_allowed")):
            return False
        version = getattr(change.after, change.scope)
        if version in seen[change.scope]:
            return False
        seen[change.scope].add(version)
        current = change.after

    return current == rechecked


def matches_revocation_scenario(expected, initial, changes, issued, locked, rechecked,
                                wait_started, lock_acquired, checked_at, expires_at):
    """Compare independent synthetic (scope, writer transaction, eligibility) steps."""
    if type(expected) is not tuple or type(changes) is not tuple or len(expected) != len(changes):
        return False
    if not matches_revocation(initial, changes, issued, locked, rechecked,
                              wait_started, lock_acquired, checked_at, expires_at):
        return False
    return _matches_steps(expected, changes)


def _matches_steps(expected, changes):
    for step, change in zip(expected, changes):
        if type(step) is not tuple or len(step) != 3:
            return False
        scope, writer_tx, allowed = step
        if (not _label(scope) or not _label(writer_tx) or type(allowed) is not bool
                or scope != change.scope or writer_tx != change.writer_tx
                or allowed is not getattr(change.after, scope + "_allowed")):
            return False
    return True


def matches_wait_revocation(binding, pending, original, deadline, closure, expected, changes,
                            wait_started, committed_at, lock_acquired, rechecked):
    """§3.10.1: revocation commits while result lookup waits for authorization.

    Ordered ticks distinguish the wait, each writer commit, lock acquisition and
    fresh read. This fixture uses one writer transaction per observed change.
    The committed activation retains its original versions even after rejoining.
    """
    from runtime_activation_recovery import matches_closed_response

    if not matches_closed_response(binding, pending, original, "revoked", closure):
        return False
    if (type(deadline) is not int or deadline != pending.proof_exp
            or type(expected) is not tuple or type(changes) is not tuple or not changes
            or type(committed_at) is not tuple or not _snapshot(rechecked)
            or len(expected) != len(changes) or len(committed_at) != len(changes)):
        return False
    times = (wait_started,) + committed_at + (lock_acquired, closure.checked_at)
    if (not all(type(t) is int for t in times) or wait_started < pending.result_time
            or any(a >= b for a, b in zip(times, times[1:]))):
        return False

    initial = Snapshot(binding[4], binding[5], True, True)
    if (not _matches_chain(initial, changes, rechecked)
            or not _matches_steps(expected, changes)):
        return False
    used = {pending.transaction, pending.nonce_commit, closure.nonce_commit}
    revoked = False
    for change in changes:
        if change.writer_tx in used:
            return False
        used.add(change.writer_tx)
        key = change.scope + "_allowed"
        if getattr(change.before, key) and not getattr(change.after, key):
            revoked = True
    return revoked
