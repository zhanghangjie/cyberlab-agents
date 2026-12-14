"""R-064. Correlate synthetic first-access observations, never real credentials or SQL."""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Access:
    channel: str
    request: str
    issued: tuple  # session, sandbox, generation, owner, account version, membership version
    prepared: tuple
    locked: tuple
    released: tuple
    caller: str
    context: str
    nonce: str
    prepared_at: int
    signed_at: int
    verified_at: int
    nonce_commit: str
    ticket_commit: str
    ticket: str
    credential_exp: int
    lease_end: int
    grace_end: int
    proof_exp: int
    upstream: str
    proof: tuple  # transaction, request, binding, evidence, source
    reference: str
    lock_time: int
    result_time: int
    transaction: str
    outcome: str
    writes: tuple  # ordered, durable effects (transaction, effect, subject)
    delivery: str


def _binding(value):
    return (type(value) is tuple and len(value) == 6
            and all(type(v) is str and v for v in value))


def _valid(a, binding):
    if type(a) is not Access or any(type(getattr(a, f.name)) is not f.type for f in fields(a)):
        return False
    if not all(_binding(b) and b == binding for b in (a.issued, a.prepared, a.locked, a.released)):
        return False
    if (a.caller != "range_proxy" or a.context != "isolated_sm_validator"
            or not all((a.request, a.nonce, a.nonce_commit, a.transaction, a.reference))):
        return False
    if not (0 <= a.prepared_at <= a.verified_at <= a.lock_time
            <= a.result_time < a.proof_exp
            <= min(a.credential_exp, a.lease_end, a.grace_end)
            and abs(a.signed_at - a.verified_at) <= 30):
        return False
    if a.channel == "range":
        if a.ticket_commit or a.ticket or a.upstream != "complete_2xx" or a.proof_exp > a.prepared_at + 60:
            return False
    elif a.channel == "terminal":
        if not a.ticket_commit or not a.ticket or a.upstream != "same_attach_connected":
            return False
    else:
        return False
    if not (len(a.proof) == 5 and _binding(a.proof[2])
            and all(type(v) is str for v in a.proof[:2] + a.proof[3:])
            and a.proof == (a.transaction, a.request, binding, a.reference, a.channel)):
        return False
    return all(type(row) is tuple and len(row) == 3 and all(type(v) is str for v in row)
               and row[0] == a.transaction for row in a.writes)


def matches_activation(binding, observations):
    """One generation, ordered by lock time. Includes a possible second-event rollback."""
    if not _binding(binding) or type(observations) is not tuple or not observations:
        return False
    transactions, nonces, requests, references = set(), set(), set(), set()
    tickets = set()
    first = None
    previous_lock = -1
    for a in observations:
        if not _valid(a, binding) or a.lock_time < previous_lock:
            return False
        previous_lock = a.lock_time
        # Independent nonce and ticket commits survive even a full business rollback.
        for tx in (a.nonce_commit, a.transaction) + ((a.ticket_commit,) if a.ticket_commit else ()):
            if tx in transactions:
                return False
            transactions.add(tx)
        if a.nonce in nonces or a.request in requests or a.reference in references:
            return False
        if a.ticket:
            if a.ticket in tickets:
                return False
            tickets.add(a.ticket)
        nonces.add(a.nonce)
        requests.add(a.request)
        references.add(a.reference)
        if a.outcome == "second_event_failed":
            if first or a.writes or a.delivery != "withheld":
                return False
            continue
        if a.delivery != "confirmed_once":
            return False
        effects = tuple(row[1:] for row in a.writes)
        common = (("consume", a.reference), ("result", a.request))
        if first:
            if a.outcome != "already_active" or sorted(effects) != sorted(common):
                return False
            continue
        first = a.request
        session, sandbox = binding[:2]
        events = (("sandbox.running", sandbox), ("session.activated", a.channel))
        statuses = (("running", sandbox), ("active", session))
        if (a.outcome != "first" or len(effects) != 6
                or set(effects) != set(common + statuses + events)
                or effects.index(events[0]) >= effects.index(events[1])):
            return False
    return True
