"""R-064 synthetic competing requests for one lost session, in post-lock order."""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Admission:
    transaction: str
    key: str
    source: str
    scope: tuple  # student, class, assignment, scenario
    authorized: bool
    window_open: bool
    loss: tuple
    released: tuple
    available: tuple  # remaining attempts, active sessions, range slots and host slots
    result: str
    target: str
    provisioned: tuple  # after commit: session, sandbox, generation, credential, scope
    writes: tuple
    original_score: int
    inherited: tuple


def _strings(row, size):
    return type(row) is tuple and len(row) == size and all(type(s) is str and s for s in row)


def _complete(a, number, old):
    if len(a.writes) != 5 or not all(_strings(w, 3) for w in a.writes):
        return False
    if len(a.provisioned) != 5 or not _strings(a.provisioned[:4], 4):
        return False
    session, box, generation, credential, scope = a.provisioned
    if (scope != a.scope or box == "box" or generation == "g1" or credential == "credential1"
            or session != a.target or session in old or len(set(a.provisioned[:4])) != 4):
        return False
    if not all(w[0] == a.transaction for w in a.writes):
        return False
    tx = a.transaction
    return set(a.writes) == {(tx, "created", session), (tx, "predecessor", a.source),
                             (tx, "provision", session), (tx, "event", session),
                             (tx, "attempt", str(number))}


def matches_rebuild(history, requests):
    """Fixed original scope, identity and score. Inputs reflect each post-lock snapshot."""
    if type(history) is not tuple or type(requests) is not tuple or not requests:
        return False
    old, numbers = set(), set()
    for row in history:
        if (type(row) is not tuple or len(row) != 2 or type(row[0]) is not str or not row[0]
                or type(row[1]) is not int or row[1] < 1 or row[0] in old or row[1] in numbers):
            return False
        old.add(row[0])
        numbers.add(row[1])
    if "old" not in old:
        return False
    transactions = set()
    prior = {"old-key": ("", "old")}
    successor = None
    for a in requests:
        if type(a) is not Admission or any(type(getattr(a, f.name)) is not f.type for f in fields(a)):
            return False
        if not a.transaction or a.transaction in transactions or not a.key or a.inherited:
            return False
        transactions.add(a.transaction)
        if a.original_score != 84 or len(a.available) != 4 or not all(
                type(v) is int and v >= 0 for v in a.available):
            return False
        owner = ("student", "class", "assignment", "scenario")
        if not a.authorized or not a.window_open or a.scope != owner or (a.source and a.source not in old):
            result, target = "denied", ""
        elif a.key in prior:
            source, previous = prior[a.key]
            result, target = ("read", previous) if a.source == source else ("key_conflict", "")
        elif a.source != "old":
            result, target = "denied", ""
        elif (successor or a.loss != ("old", "box", "g1", "loss", "aborted", "handed")
              or a.released != ("box", "g1", "absent", "no_pending", "slot_returned", "visible")):
            result, target = "conflict", ""
        elif not all(a.available):
            result, target = "quota", ""
        else:
            if a.result != "created" or not _complete(a, max(numbers) + 1, old):
                return False
            successor = a.target
            prior[a.key] = (a.source, a.target)
            continue
        if a.result != result or a.target != target or a.writes or a.provisioned:
            return False
    return True
