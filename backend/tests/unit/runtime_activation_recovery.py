"""Synthetic HTTP activation ACK loss, phase2 §3.10.1. No real request material."""

from dataclasses import dataclass, fields, replace

from runtime_activation_evidence import Access, matches_activation


@dataclass(frozen=True)
class Lookup:
    source: str
    record: Access
    nonce: str
    nonce_commit: str
    checked_at: int
    current_binding: tuple
    authorized: bool
    running_active: bool
    ack_verified: bool
    original_connection: bool
    original_response: bool
    business_writes: tuple
    upstream_retries: int
    releases: int
    early_notifications: int


def matches_recovered_release(binding, pending, lookup, *, winner=None):
    """Check a single successful release at checked_at, never decide an unknown commit."""
    return _valid_lookup(binding, pending, lookup, winner) and lookup.releases == 1


def _valid_lookup(binding, pending, lookup, winner, winner_channel="terminal"):
    """Verify original request eligibility independently of observed sends.

    Pending writes are proposed effects. Only the independent result read supplies
    durable effects. Both observations precede release. Nonce commits are separate
    from business writes. Source, current checks and ACK verification are synthetic.
    """
    if type(lookup) is not Lookup or any(
        type(getattr(lookup, field.name)) is not field.type for field in fields(lookup)
    ):
        return False
    if type(pending) is not Access or lookup.record is pending:
        return False
    committed = lookup.record
    if lookup.source != "committed_result" or not lookup.ack_verified:
        return False
    prior = ()
    if winner is not None:
        # Only the paired history can supply a verified HTTP winner.
        if (not matches_activation(binding, (winner,)) or winner.channel != winner_channel
                or winner.outcome != "first" or winner.delivery != "confirmed_once"
                or lookup.nonce == winner.nonce
                or lookup.nonce_commit in (winner.transaction, winner.nonce_commit, winner.ticket_commit)):
            return False
        prior = (winner,)
    expected = "already_active" if prior else "first"
    for sample in (pending, committed):
        if any(type(getattr(sample, f.name)) is not f.type for f in fields(sample)):
            return False
        if sample.channel != "range" or sample.outcome != expected or sample.delivery != "withheld":
            return False
        # Validate each projection independently before comparing nested evidence.
        confirmed = replace(sample, delivery="confirmed_once")
        if not matches_activation(binding, prior + (confirmed,)):
            return False
    if prior and winner.result_time > committed.lock_time:
        return False
    if pending != committed or not committed.result_time <= lookup.checked_at < committed.proof_exp:
        return False
    if not lookup.nonce.strip() or lookup.nonce == committed.nonce:
        return False
    if not lookup.nonce_commit.strip() or lookup.nonce_commit in (
        committed.nonce_commit, committed.transaction
    ):
        return False
    return (
        all(type(value) is str for value in lookup.current_binding)
        and lookup.current_binding == binding
        and lookup.authorized and lookup.running_active
        and lookup.original_connection and lookup.original_response
        and not lookup.business_writes and lookup.upstream_retries == 0
        and lookup.early_notifications == 0
    )


def _target(pair):
    return (type(pair) is tuple and len(pair) == 2
            and all(type(label) is str and label.strip() for label in pair))


def matches_release_history(binding, pending, original, expected, observations, *, winner=None):
    """One HTTP request, all result checks valid, exactly one send to its original target.

    Each expected step fixes (nonce, nonce_commit, candidate target). Observations
    are (lookup, candidate target, actual send targets). A competing target cannot
    receive the response. Original connection/response flags always refer to the
    original request. Any failed check excludes this successful history.
    """
    return _history(binding, pending, original, expected, observations, winner, "terminal")


def _history(binding, pending, original, expected, observations, winner, winner_channel):
    if (not _target(original) or type(expected) is not tuple or type(observations) is not tuple
            or len(expected) != len(observations)):
        return False
    nonces, commits = set(), set()
    previous, sent = -1, 0
    for step, observed in zip(expected, observations):
        if (type(step) is not tuple or len(step) != 3 or not _target(step[2])
                or type(step[0]) is not str or type(step[1]) is not str
                or type(observed) is not tuple or len(observed) != 3):
            return False
        lookup, target, sends = observed
        if (not _target(target) or type(sends) is not tuple
                or not _valid_lookup(binding, pending, lookup, winner, winner_channel)
                or step != (lookup.nonce, lookup.nonce_commit, target)
                or lookup.nonce in nonces or lookup.nonce_commit in commits
                or lookup.checked_at < previous or lookup.releases != len(sends)):
            return False
        if sends and (len(sends) != 1 or not _target(sends[0])
                      or sends[0] != original or target != original):
            return False
        nonces.add(lookup.nonce)
        commits.add(lookup.nonce_commit)
        previous = lookup.checked_at
        sent += len(sends)
    return sent == 1


def matches_two_http_histories(binding, first, second, *, winner=None):
    """Two independent HTTP connections in one generation, §3.10.1.

    Histories are (pending, original, expected, observations). Either a terminal
    already won or the first history proves HTTP activation. Independent result
    lookups may finish in either order.
    """
    if not all(type(item) is tuple and len(item) == 4 for item in (first, second)):
        return False
    if not matches_release_history(binding, *first, winner=winner):
        return False
    left, left_target, _, left_reads = first
    right, right_target, _, right_reads = second
    if winner is None:
        # A complete first history proves an independent read and exactly one send.
        prior = replace(left_reads[0][0].record, delivery="confirmed_once")
        if not _history(binding, *second, prior, "range"):
            return False
    elif not matches_release_history(binding, *second, winner=winner):
        return False
    if (left_target[0] == right_target[0] or left_target[1] == right_target[1]
            or left.request == right.request or left.reference == right.reference):
        return False

    # Each history already excludes collisions with the shared terminal winner.
    nonces, transactions = set(), set()
    for request, reads in ((left, left_reads), (right, right_reads)):
        nonces.add(request.nonce)
        transactions.update((request.transaction, request.nonce_commit))
        for lookup, _, _ in reads:
            nonces.add(lookup.nonce)
            transactions.add(lookup.nonce_commit)
    count = len(left_reads) + len(right_reads)
    return len(nonces) == count + 2 and len(transactions) == count + 4


@dataclass(frozen=True)
class Closure:
    request: str
    transaction: str
    target: tuple
    nonce: str
    nonce_commit: str
    checked_at: int
    trace: tuple
    committed_record: Access | None
    sends: tuple
    business_writes: tuple
    retries: int
    early_notifications: int


def matches_closed_response(binding, pending, original, reason, observed):
    """Synthetic §5.7.1 closure after one HTTP commit attempt, not proof of rollback.

    Pending effects are proposals. Only a committed read supplies durable evidence.
    The complete ordered trace and cumulative side effects refer to the same target.
    """
    if (type(reason) is not str or reason not in ("unknown", "revoked", "disconnected", "response_lost")
            or type(observed) is not Closure or type(pending) is not Access
            or not _target(original) or not _target(observed.target) or observed.target != original):
        return False
    if any(type(getattr(observed, f.name)) is not f.type for f in fields(observed)
           if f.name != "committed_record"):
        return False
    if (not all(type(step) is str for step in observed.trace)
            or observed.trace != ("commit_sent", "ack_lost", "lookup", reason, "closed")
            or observed.sends or observed.business_writes or observed.retries or observed.early_notifications):
        return False
    read = observed.committed_record
    if reason == "unknown":
        if read is not None:
            return False
    elif type(read) is not Access or read is pending:
        return False

    for sample in ((pending,) if read is None else (pending, read)):
        if (any(type(getattr(sample, f.name)) is not f.type for f in fields(sample))
                or sample.delivery != "withheld" or sample.channel != "range" or sample.outcome != "first"):
            return False
        # Check only the shape of the proposed first conversion, never infer delivery.
        if not matches_activation(binding, (replace(sample, delivery="confirmed_once"),)):
            return False
    return (
        (read is None or read == pending)
        and observed.request == pending.request and observed.transaction == pending.transaction
        and pending.result_time <= observed.checked_at < pending.proof_exp
        and bool(observed.nonce.strip()) and observed.nonce != pending.nonce
        and bool(observed.nonce_commit.strip())
        and observed.nonce_commit not in (pending.transaction, pending.nonce_commit)
    )


@dataclass(frozen=True)
class ExpiryClosure:
    request: str
    target: tuple
    decision_at: int
    trace: tuple
    sends: tuple
    retries: int
    business_writes: tuple
    history_at: int
    history_binding: tuple
    history: tuple


def matches_expiry_closure(binding, pending, original, deadline, lookup, observed):
    """§3.10.1: a timely result does not authorize a late send.

    Deadline comes from the independent preparation fixture. After closure only
    the original state transitions and business events are observed, never a
    fresh lookup of an expired result. Labels are synthetic, not response data.
    """
    if (type(deadline) is not int or not _target(original)
            or type(observed) is not ExpiryClosure
            or any(type(getattr(observed, f.name)) is not f.type for f in fields(observed))):
        return False
    if (not _valid_lookup(binding, pending, lookup, None) or lookup.releases
            or deadline != pending.proof_exp
            or not lookup.checked_at < deadline <= observed.decision_at <= observed.history_at):
        return False
    if (observed.request != pending.request or not _target(observed.target)
            or observed.target != original or observed.sends or observed.retries or observed.business_writes
            or not all(type(step) is str for step in observed.trace)
            or observed.trace != ("verified", "expired", "discarded", "closed", "history_read")):
        return False
    if (not all(type(value) is str for value in observed.history_binding)
            or observed.history_binding != binding or len(observed.history) != 4):
        return False
    for row in observed.history:
        if (type(row) is not tuple or len(row) != 3 or not all(type(item) is str for item in row)
                or row[0] != pending.transaction):
            return False
    projected = tuple(row for row in lookup.record.writes if row[1] not in ("consume", "result"))
    events = ("sandbox.running", "session.activated")
    return (set(observed.history) == set(projected)
            and tuple(row[1] for row in observed.history if row[1] in events) == events)


@dataclass(frozen=True)
class Preparation:
    request: str
    binding: tuple
    prepared_at: int
    credential_exp: int
    lease_end: int
    grace_end: int
    proof_exp: int


def matches_prepared_release(original, pending, lookup, current_lease_end, current_grace_end):
    """§3.10.1: compare with independent issue-time facts before checking current cutoffs."""
    if (type(original) is not Preparation
            or any(type(getattr(original, f.name)) is not f.type for f in fields(original))
            or type(current_lease_end) is not int or type(current_grace_end) is not int
            or not matches_recovered_release(original.binding, pending, lookup)):
        return False
    return _same_preparation(original, pending) and lookup.checked_at < min(current_lease_end, current_grace_end)


def _same_preparation(original, pending):
    return (original.request == pending.request and original.prepared_at == pending.prepared_at
            and original.credential_exp == pending.credential_exp
            and original.lease_end == pending.lease_end and original.grace_end == pending.grace_end
            and original.proof_exp == pending.proof_exp)


def matches_prepared_history(original, pending, target, expected, observations, deadlines):
    """Each current lease and grace reading belongs to one authenticated result check."""
    if (type(original) is not Preparation
            or any(type(getattr(original, f.name)) is not f.type for f in fields(original))
            or not matches_release_history(original.binding, pending, target, expected, observations)
            or not _same_preparation(original, pending)
            or type(deadlines) is not tuple or len(deadlines) != len(observations)):
        return False
    for (lookup, _, _), row in zip(observations, deadlines):
        if (type(row) is not tuple or len(row) != 5
                or type(row[0]) is not str or type(row[1]) is not str
                or not all(type(value) is int for value in row[2:])
                or row[:3] != (lookup.nonce, lookup.nonce_commit, lookup.checked_at)
                or lookup.checked_at >= min(row[3], row[4])):
            return False
    return True
