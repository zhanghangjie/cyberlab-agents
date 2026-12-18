"""R-064 synthetic observations for loss handoff and competing rebuild requests."""

import unittest
from dataclasses import fields, replace

from runtime_handoff_evidence import Loss, Scan, matches_handoff
from runtime_handoff_evidence import Handoff, handoff_progress, matches_prior_end
from runtime_rebuild_evidence import Admission, matches_rebuild, matches_linked_rebuild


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


NEW = replace(CREATE, original_score=None)
WAIT = replace(SCAN, other_key="busy", after=(), writes=(), disposition="wait")
PENDING = replace(REJECT, original_score=None, loss=REJECT.loss[:4] + ("active", "pending"))


def linked(scans, counts, *requests, loss=LOSS):
    return matches_linked_rebuild(loss, scans, HISTORY, requests, counts)


class LossOrderTests(unittest.TestCase):
    """§5.7.2: verify both commits and what each admission could already see."""

    def test_prior_end_or_stop_prevents_loss(self):
        for pair in (("ready", "provisioning"), ("running", "active")):
            for reason in ("already_stopping", "already_ended"):
                prior = replace(LOSS, locked=(*pair, reason), writes=())
                self.assertTrue(matches_prior_end(prior, ()))
                self.assertFalse(matches_handoff(prior, ()))
                self.assertFalse(matches_prior_end(prior, (SCAN,)))
                self.assertFalse(matches_prior_end(replace(prior, writes=LOSS.writes), ()))
                self.assertFalse(linked((), (0,), NEW, loss=prior))
            unknown = replace(LOSS, locked=(*pair, "unknown"), writes=())
            self.assertIsNone(handoff_progress(unknown, ()))

    def test_cleanup_cannot_substitute_for_committed_abort(self):
        rollback = Scan(SOURCE, "rb", 45, "rolled_back", (), (), "clear", (), (), "rescan")
        scans = (rollback, SCAN, REPEAT)
        failed = replace(LOSS, writes=())
        self.assertEqual(handoff_progress(failed, ()), (Handoff.NOT_COMMITTED, None))
        self.assertFalse(linked((), (0,), PENDING, loss=failed))
        self.assertEqual(handoff_progress(LOSS, scans), (Handoff.HANDED, 2))
        for pair in (("ready", "provisioning"), ("running", "active")):
            loss = replace(LOSS, locked=(*pair, "missing_no_race"))
            pending = replace(PENDING, loss=swap(PENDING.loss, 4, pair[1]))
            self.assertTrue(linked((), (0,), pending, loss=loss))
            self.assertFalse(linked((), (0,), NEW, loss=loss))
            for count in range(4):
                self.assertEqual(linked(scans, (count,), NEW, loss=loss), count >= 2)
                self.assertEqual(linked(scans, (count,), pending, loss=loss), count < 2)
            self.assertTrue(linked(scans, (1, 2), pending, NEW, loss=loss))

    def test_busy_can_defer_queue_alone_or_abort_as_well(self):
        later = replace(SCAN, transaction="late", at=60,
                        writes=tuple(("late", *row[1:]) for row in SCAN.writes))
        handed = replace(WAIT, writes=ABORT)
        queued = replace(later, writes=later.writes[3:])
        self.assertEqual(handoff_progress(LOSS, (WAIT,)), (Handoff.PENDING, None))
        self.assertTrue(linked((WAIT,), (1,), PENDING))
        self.assertFalse(linked((WAIT,), (1,), NEW))
        self.assertFalse(linked((WAIT, later), (1,), NEW))
        self.assertTrue(linked((WAIT, later), (2,), NEW))
        self.assertTrue(linked((handed, queued), (1,), NEW))
        self.assertTrue(linked((handed, queued), (2,), NEW))
        self.assertFalse(linked((handed, later), (2,), NEW))
        duplicate = replace(queued, before=TASK)
        self.assertFalse(linked((SCAN, duplicate), (2,), NEW))

    def test_terminal_evaluation_task_is_not_the_handoff(self):
        for status, result in (("failed", "pending"), ("cancelled", "pending"), ("succeeded", "recheck")):
            task = TASK[:-2] + (status, 1)
            scan = replace(SCAN, before=task, after=task, writes=ABORT, disposition=result)
            self.assertFalse(linked((scan,), (0,), NEW))
            self.assertTrue(linked((scan,), (1,), NEW))

    def test_grade_is_original_only_and_cannot_authorize_early_creation(self):
        self.assertFalse(matches_rebuild(HISTORY, (NEW,)))
        self.assertFalse(linked((SCAN,), (1,), CREATE))
        for value in (0, 1, 84, 100):
            grade = ("old", "evaluation", value)
            loss = replace(LOSS, grade=grade)
            scan = replace(SCAN, grade=grade, writes=ABORT, after=(), disposition="evaluated")
            good = replace(CREATE, original_score=value)
            self.assertTrue(linked((scan,), (1,), good, loss=loss))
            self.assertFalse(linked((scan,), (0,), good, loss=loss))
            for bad in (None, bool(value), float(value), value+1):
                self.assertFalse(linked((scan,), (1,), replace(good, original_score=bad), loss=loss))
            self.assertFalse(linked((scan,), (1,), replace(good, inherited=(value,)), loss=loss))

    def test_visible_prefix_replay_and_uniqueness(self):
        scans = (SCAN, REPEAT)
        read = replace(REJECT, result="read", target="next", available=(0, 0, 0, 0), original_score=None)
        for counts in ((1, 1), (1, 2), (2, 2)):
            self.assertTrue(linked(scans, counts, NEW, read))
        for counts in (None, (), (1,), (1, 2, 2), [1, 2], (True, 2), (1, 2.0), (2, 1), (1, 3)):
            self.assertFalse(linked(scans, counts, NEW, read))
        self.assertFalse(linked(scans, (-1,), PENDING))
        self.assertFalse(linked(scans, (1, 2), NEW, replace(read, writes=NEW.writes)))
        self.assertFalse(linked(scans, (1, 2), NEW, replace(read, key="other")))
        self.assertTrue(linked(scans, (1, 2), NEW, replace(REJECT, key="other", original_score=None)))

    def test_source_identity_and_transactions(self):
        old = replace(REJECT, key="old-key", source="", target="old", result="read", original_score=None)
        self.assertTrue(linked((SCAN, REPEAT), (0,), old))
        for tx in ("m", "w", "r"):
            reused = replace(old, transaction=tx)
            self.assertFalse(linked((SCAN, REPEAT), (0,), reused))
        for i, label in enumerate(SOURCE):
            writes = tuple(tuple("x" if v == label else v for v in row) for row in LOSS.writes)
            other = replace(LOSS, binding=swap(SOURCE, i, "x"), writes=writes)
            self.assertTrue(matches_handoff(other, ()))
            self.assertFalse(linked((), (0,), PENDING, loss=other))
        for i in range(4):
            self.assertFalse(linked((), (0,), replace(PENDING, loss=swap(PENDING.loss, i, "x"))))
        self.assertFalse(linked((), (0,), replace(PENDING, released=swap(PENDING.released, 1, "x"))))

    def test_nested_types_checked_before_equality(self):
        class Alias(str):
            def __eq__(self, other):
                raise AssertionError("unexpected field comparison")

            __ne__ = __eq__

        bad = replace(LOSS, locked=swap(LOSS.locked, 2, Alias("already_stopping")))
        self.assertFalse(matches_handoff(bad, (SCAN,)))
        self.assertFalse(matches_handoff(LOSS, (SCAN, replace(REPEAT, before=swap(TASK, 1, Alias("old"))))))
        forged = (swap(ABORT[0], 1, Alias("worker")), *SCAN.writes[1:])
        self.assertFalse(linked((replace(SCAN, writes=forged),), (1,), NEW))
        scope = swap(SCOPE, 0, Alias("student"))
        for request in (replace(NEW, loss=swap(NEW.loss, 0, Alias("old"))),
                        replace(NEW, released=swap(NEW.released, 1, Alias("g1"))),
                        replace(NEW, scope=scope), replace(NEW, provisioned=swap(NEW.provisioned, 4, scope))):
            self.assertFalse(linked((SCAN,), (1,), request))

    def test_successor_replay_checks_supplied_evidence_only(self):
        read = replace(REJECT, result="read", target="next", available=(0, 0, 0, 0), original_score=None)
        for good in (read, replace(read, loss=()), replace(read, released=()), replace(read, loss=(), released=())):
            self.assertTrue(linked((SCAN,), (1, 1), NEW, good))
        for bad in (replace(read, loss=PENDING.loss), replace(read, loss=swap(read.loss, 0, "wrong")),
                    replace(read, released=swap(read.released, 1, "wrong"))):
            self.assertFalse(linked((SCAN,), (1, 1), NEW, bad))

    def test_instance_cannot_mask_admission_field_types(self):
        forged = replace(CREATE, original_score=84.0)
        vars(forged)["__dataclass_fields__"] = {}
        self.assertTrue(matches_rebuild(HISTORY, (CREATE,)))
        self.assertFalse(matches_rebuild(HISTORY, (forged,)))
