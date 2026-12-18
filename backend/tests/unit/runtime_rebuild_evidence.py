"""R-064 synthetic competing requests for one lost session, in post-lock order."""

from dataclasses import dataclass, fields

from runtime_handoff_evidence import Handoff, handoff_progress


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
    original_score: int | None
    inherited: tuple


def _strings(row, size):
    return type(row) is tuple and len(row) == size and all(type(s) is str and s for s in row)


def _complete(a, number, old):
    if len(a.writes) != 5 or not all(_strings(w, 3) for w in a.writes):
        return False
    if len(a.provisioned) != 5 or not _strings(a.provisioned[:4], 4):
        return False
    session, box, generation, credential, scope = a.provisioned
    if (not _strings(scope, 4) or scope != a.scope or box == "box" or generation == "g1"
            or credential == "credential1"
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
    return _matches_rebuild(history, requests, 84, set())


def matches_linked_rebuild(loss, scans, history, requests, visible_counts):
    """Each count is the independently verified prefix visible at this request's lock."""
    progress = handoff_progress(loss, scans)
    if progress is None or progress[0] not in (Handoff.PENDING, Handoff.HANDED):
        return False
    if loss.binding != ("old", "box", "g1", "student", "loss"):
        return False
    if (type(visible_counts) is not tuple or type(requests) is not tuple
            or len(visible_counts) != len(requests)):
        return False
    first_abort = progress[1]
    snapshots = []
    previous = 0
    for count in visible_counts:
        if type(count) is not int or not previous <= count <= len(scans):
            return False
        previous = count
        handed = first_abort is not None and first_abort <= count
        snapshots.append(("aborted", "handed") if handed else (loss.locked[1], "pending"))
    transactions = {loss.transaction, *(s.transaction for s in scans)}
    score = loss.grade[2] if loss.grade else None
    return _matches_rebuild(history, requests, score, transactions, snapshots)


def _valid_admission(a, score):
    if type(a) is not Admission:
        return False
    for field in fields(Admission):
        expected = type(score) if field.name == "original_score" else field.type
        if type(getattr(a, field.name, ...)) is not expected:
            return False
    return (a.original_score == score
            and all(type(v) is str for row in (a.scope, a.loss, a.released) for v in row))


def _matches_rebuild(history, requests, score, transactions, snapshots=None):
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
    prior = {"old-key": ("", "old")}
    successor = None
    for index, a in enumerate(requests):
        if not _valid_admission(a, score):
            return False
        if not a.transaction or a.transaction in transactions or not a.key or a.inherited:
            return False
        transactions.add(a.transaction)
        if len(a.available) != 4 or not all(type(v) is int and v >= 0 for v in a.available):
            return False
        owner = ("student", "class", "assignment", "scenario")
        if not a.authorized or not a.window_open or a.scope != owner or (a.source and a.source not in old):
            result, target = "denied", ""
        elif a.key in prior:
            source, previous = prior[a.key]
            result, target = ("read", previous) if a.source == source else ("key_conflict", "")
            if snapshots is not None and result == "read" and source == "old":
                # Replay need not fetch cleanup or quota again. Reject contradictory evidence.
                if (snapshots[index] != ("aborted", "handed")
                        or (a.loss and a.loss != ("old", "box", "g1", "loss", *snapshots[index]))
                        or (a.released and a.released[:2] != ("box", "g1"))):
                    return False
        elif a.source != "old":
            result, target = "denied", ""
        elif snapshots is not None and (
                a.loss != ("old", "box", "g1", "loss", *snapshots[index])
                or a.released[:2] != ("box", "g1")):
            return False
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
