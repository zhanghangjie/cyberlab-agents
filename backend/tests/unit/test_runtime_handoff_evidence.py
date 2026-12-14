"""R-064 synthetic observations for loss handoff and competing rebuild requests."""

import unittest
from dataclasses import fields, replace

from runtime_handoff_evidence import Loss, Scan, matches_handoff
from runtime_rebuild_evidence import Admission, matches_rebuild


SOURCE = ("old", "box", "g1", "student", "loss")
LOSS = Loss(SOURCE, ("running", "active", "missing_no_race"), 40, "m", (
    ("m", "sm", "sandbox_lost", "g1", "loss"),
    ("m", "sm", "failed", "box", "SANDBOX_NOT_FOUND"),
    ("m", "sm", "sandbox.failed", "box", "loss"),
), ())
TASK = ("tsk_01ARZ3NDEKTSV4RRFFQ69G5FAV", "old", "student", "evaluator", "agent_run",
        "sandbox-lost-evaluation:old", "old", 5, 2, 30, "queued", 0)
ABORT = (("w", "worker", "aborted", "old", "loss", "sandbox_failed", 40),
         ("w", "worker", "sealed", "old"), ("w", "worker", "session.aborted", "old"))
QUEUE = (("w", "dispatcher", "enqueue", TASK[0]), ("w", "worker", "task.queued", TASK[0]))
SCAN = Scan(SOURCE, "w", 50, "verified_commit", (), TASK, "clear", ABORT + QUEUE, (), "queued")
REPEAT = Scan(SOURCE, "r", 51, "verified_commit", TASK, TASK, "clear", (), (), "reuse")
HISTORY = (("old", 2), ("later", 4), ("first", 1), ("other", 3))
SCOPE = ("student", "class", "assignment", "scenario")
CREATE = Admission(
    "new", "key-a", "old", SCOPE, True, True, ("old", "box", "g1", "loss", "aborted", "handed"),
    ("box", "g1", "absent", "no_pending", "slot_returned", "visible"), (1, 1, 1, 1),
    "created", "next", ("next", "box2", "g2", "credential2", SCOPE),
    (("new", "created", "next"), ("new", "predecessor", "old"), ("new", "provision", "next"),
     ("new", "event", "next"), ("new", "attempt", "5")), 84, (),
)
REJECT = replace(CREATE, transaction="deny", result="conflict", target="", writes=(), provisioned=())


def swap(row, i, value):
    return row[:i] + (value,) + row[i+1:]


class HandoffTests(unittest.TestCase):
    def test_commit_boundaries_and_rescan(self):
        failed = replace(LOSS, writes=())
        self.assertTrue(matches_handoff(failed, ()))
        self.assertFalse(matches_handoff(failed, (SCAN,)))
        self.assertTrue(matches_handoff(LOSS, ()))
        rollback = Scan(SOURCE, "rb", 45, "rolled_back", (), (), "clear", (), (), "rescan")
        self.assertTrue(matches_handoff(LOSS, (rollback, SCAN, REPEAT)))
        self.assertFalse(matches_handoff(LOSS, (replace(rollback, writes=ABORT),)))
        self.assertFalse(matches_handoff(LOSS, (SCAN, SCAN)))
        self.assertFalse(matches_handoff(LOSS, (SCAN, replace(REPEAT, writes=ABORT))))
        for item in (LOSS, SCAN):
            for i in range(len(item.writes)):
                cut = item.writes[:i] + item.writes[i+1:]
                bad = replace(item, writes=cut)
                pair = (bad, SCAN) if item is LOSS else (LOSS, bad)
                self.assertFalse(matches_handoff(pair[0], (pair[1],)))
        for bad in (replace(SCAN, transaction="m"), replace(SCAN, at=39),
                    replace(SCAN, writes=QUEUE + ABORT), replace(SCAN, observed="unknown")):
            self.assertFalse(matches_handoff(LOSS, (bad,)))

    def test_mismatches_and_task_parameters(self):
        for i in range(len(SOURCE)):
            self.assertFalse(matches_handoff(LOSS, (replace(SCAN, binding=swap(SOURCE, i, "x")),)))
        for i, bad in enumerate(("another", "other", "caller", "coder", "log", "wrong-key",
                                 "new", 4, 3, 31, "running", False)):
            self.assertFalse(matches_handoff(LOSS, (replace(SCAN, after=swap(TASK, i, bad)),)))
        for field in fields(SCAN):
            self.assertFalse(matches_handoff(LOSS, (replace(SCAN, **{field.name: True}),)))
        for race in ("unknown", "expired", "already_stopping"):
            lost = replace(LOSS, locked=("running", "active", race))
            self.assertFalse(matches_handoff(lost, (SCAN,)))

    def test_unrelated_inflight_task_and_later_recheck(self):
        wait = replace(SCAN, other_key="busy", after=(), writes=(), disposition="wait")
        self.assertTrue(matches_handoff(LOSS, (wait,)))
        self.assertFalse(matches_handoff(LOSS, (replace(SCAN, other_key="busy"),)))
        later = replace(SCAN, transaction="late", at=60,
                        writes=tuple(("late", *w[1:]) for w in SCAN.writes))
        self.assertTrue(matches_handoff(LOSS, (wait, later)))
        self.assertTrue(matches_handoff(LOSS, (replace(wait, writes=ABORT),
                                                replace(later, writes=later.writes[3:]))))

    def test_existing_task_keeps_attempts_and_status(self):
        for status, outcome in (("running", "reuse"), ("failed", "pending"),
                                ("cancelled", "pending"), ("succeeded", "recheck")):
            task = TASK[:-2] + (status, 1)
            scan = replace(SCAN, before=task, after=task, writes=ABORT, disposition=outcome)
            self.assertTrue(matches_handoff(LOSS, (scan,)))
            for bad in (replace(scan, after=TASK), replace(scan, disposition="evaluated"),
                        replace(scan, writes=ABORT + (("w", "worker", "evaluation.retry_requested"),))):
                self.assertFalse(matches_handoff(LOSS, (bad,)))

    def test_claim_counts_follow_task_status(self):
        for status, outcome, counts in (
            ("queued", "reuse", (0, 1, 2)), ("running", "reuse", (1, 2, 3)),
            ("succeeded", "recheck", (1, 2, 3)), ("failed", "pending", (1, 2, 3)),
            ("cancelled", "pending", (0, 1, 2, 3)),
        ):
            for count in (-1, 0, 1, 2, 3, 4, True):
                with self.subTest(status=status, count=count):
                    task = TASK[:-2] + (status, count)
                    scan = replace(SCAN, before=task, after=task, writes=ABORT, disposition=outcome)
                    accepted = count is not True and count in counts
                    self.assertEqual(matches_handoff(LOSS, (scan,)), accepted)

    def test_integer_score_subset(self):
        for value, valid in ((-1, False), (0, True), (100, True), (101, False), (True, False)):
            grade = ("old", "evaluation", value)
            scan = replace(SCAN, grade=grade, writes=ABORT, after=(), disposition="evaluated")
            self.assertEqual(matches_handoff(replace(LOSS, grade=grade), (scan,)), valid)

    def test_existing_evaluation_never_reassigned(self):
        grade = ("old", "evaluation", 84)
        loss = replace(LOSS, grade=grade)
        scan = replace(SCAN, grade=grade, writes=ABORT, after=(), disposition="evaluated")
        self.assertTrue(matches_handoff(loss, (scan,)))
        for bad in ((), ("next", "evaluation", 84), ("old", "different", 84), ("old", "evaluation", 85)):
            self.assertFalse(matches_handoff(loss, (replace(scan, grade=bad),)))


class RebuildTests(unittest.TestCase):
    def test_competing_requests_and_replay(self):
        for a, b in (("a", "b"), ("b", "a")):
            first, other = replace(CREATE, key=a), replace(REJECT, key=b)
            replay = replace(REJECT, key=a, result="read", target="next", available=(0, 0, 0, 0))
            self.assertTrue(matches_rebuild(HISTORY, (first, other)))
            self.assertTrue(matches_rebuild(HISTORY, (first, replay)))
            self.assertFalse(matches_rebuild(HISTORY, (first, replace(replay, writes=CREATE.writes))))
            fork = replace(CREATE, key=b, transaction="fork", target="another",
                           provisioned=("another", "box3", "g3", "credential3", SCOPE),
                           writes=(("fork", "created", "another"), ("fork", "predecessor", "old"),
                                   ("fork", "provision", "another"), ("fork", "event", "another"),
                                   ("fork", "attempt", "5")))
            self.assertTrue(matches_rebuild(HISTORY, (fork,)))
            self.assertFalse(matches_rebuild(HISTORY, (first, fork)))
            self.assertFalse(matches_rebuild(HISTORY, (first, replace(fork, key=a))))
            conflict = replace(REJECT, key=a, source="later", result="key_conflict")
            self.assertTrue(matches_rebuild(HISTORY, (first, conflict)))
        old = replace(REJECT, key="old-key", source="", result="read", target="old")
        self.assertTrue(matches_rebuild(HISTORY, (old,)))
        self.assertTrue(matches_rebuild(HISTORY, (replace(REJECT, key="old-key", result="key_conflict"),)))

    def test_verified_cleanup_precedes_handoff(self):
        # Physical cleanup can finish first. A missing worker marker still blocks admission.
        pending = ("old", "box", "g1", "loss", "active", "pending")
        self.assertTrue(matches_handoff(LOSS, ()))
        self.assertTrue(matches_rebuild(HISTORY, (replace(REJECT, loss=pending),)))
        self.assertFalse(matches_rebuild(HISTORY, (replace(CREATE, loss=pending),)))
        self.assertTrue(matches_handoff(LOSS, (SCAN, REPEAT)))
        self.assertTrue(matches_rebuild(HISTORY, (CREATE,)))

    def test_history_independence_and_atomicity(self):
        self.assertTrue(matches_rebuild(HISTORY, (CREATE,)))
        for bad in (HISTORY + (("recycled", 1),), HISTORY[1:], HISTORY + (("x", True),)):
            self.assertFalse(matches_rebuild(bad, (CREATE,)))
        for i, value in enumerate(("old", "box", "g1", "credential1", SCOPE[::-1])):
            self.assertFalse(matches_rebuild(HISTORY, (replace(CREATE, provisioned=swap(
                CREATE.provisioned, i, value)),)))
        for i in range(5):
            bad = replace(CREATE, writes=CREATE.writes[:i] + CREATE.writes[i+1:])
            self.assertFalse(matches_rebuild(HISTORY, (bad,)))
        for bad in (replace(CREATE, original_score=85), replace(CREATE, inherited=(84,)),
                    replace(CREATE, writes=CREATE.writes[:-1] + (("new", "attempt", "3"),))):
            self.assertFalse(matches_rebuild(HISTORY, (bad,)))

    def test_cleanup_is_not_handoff(self):
        for field in ("loss", "released"):
            evidence = getattr(CREATE, field)
            for i in range(len(evidence)):
                change = {field: swap(evidence, i, "unknown")}
                self.assertTrue(matches_rebuild(HISTORY, (replace(REJECT, **change),)))
                self.assertFalse(matches_rebuild(HISTORY, (replace(CREATE, **change),)))

    def test_last_slot_and_current_authorization(self):
        for i in range(4):
            quota = swap(CREATE.available, i, 0)
            self.assertTrue(matches_rebuild(HISTORY, (replace(REJECT, available=quota, result="quota"),)))
            self.assertFalse(matches_rebuild(HISTORY, (replace(CREATE, available=quota),)))
            self.assertFalse(matches_rebuild(HISTORY, (replace(CREATE, scope=swap(SCOPE, i, "x")),)))
        for bad in (replace(CREATE, authorized=False), replace(CREATE, window_open=False),
                    replace(CREATE, available=(1, True, 1, 1))):
            self.assertFalse(matches_rebuild(HISTORY, (bad,)))
