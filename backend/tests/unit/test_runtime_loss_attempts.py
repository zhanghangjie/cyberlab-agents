"""R-065, §5.7.2 — continuous claims on a synthetic loss-evaluation queue entry."""
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace

from runtime_loss_attempts import Attempt, Recovery, matches_attempts
from test_runtime_handoff_evidence import ABORT, LOSS, REPEAT, SCAN, TASK, WAIT, swap


def task(state, count):
    return TASK[:-2] + (state, count)


def step(tx, at, action, before, after, actor="worker", view=None):
    event = () if after == before else (tx, "task." + after[-2], TASK[0])
    return Attempt(tx, actor, at, action, before, after, event, action in ("claim", "rollback"), view)


Q1, Q2 = task("queued", 1), task("queued", 2)
R1, R2, R3 = (task("running", n) for n in (1, 2, 3))
C1 = step("a", 60, "claim", TASK, R1)
F1 = step("b", 61, "failure", R1, Q1)
C2 = step("c", 1_000_061, "claim", Q1, R2)
F2 = step("d", 1_000_062, "failure", R2, Q2)
C3 = step("e", 4_000_062, "claim", Q2, R3)
F3 = step("f", 4_000_063, "failure", R3, task("failed", 3))
HISTORY = (C1, F1, C2, F2, C3, F3)
VIEW = Recovery("a", R1, 61, "reader", 62, "failed_without_grade", None)
RESTART = step("re", 63, "restart", R1, Q1, "recovery", VIEW)


def valid(*steps):
    return matches_attempts(LOSS, (SCAN, REPEAT), steps)


class LossAttemptTests(unittest.TestCase):
    def test_must_have_observed_actual_enqueue(self):
        reuse = replace(SCAN, before=TASK, writes=ABORT, disposition="reuse")
        later = replace(SCAN, transaction="late", at=60,
                        writes=tuple(("late", *w[1:]) for w in SCAN.writes))
        for scans in ((), (WAIT,), (reuse,), (SCAN, SCAN), (replace(SCAN, after=Q1),)):
            self.assertFalse(matches_attempts(LOSS, scans, (C1,)))
        self.assertTrue(matches_attempts(LOSS, (WAIT, later), (C1,)))
        self.assertFalse(matches_attempts(LOSS, (WAIT, later), (replace(C1, at=59),)))
        self.assertFalse(valid())

    def test_first_two_failure_delays_and_third_exhaustion(self):
        for length in range(1, 7):
            self.assertTrue(valid(*HISTORY[:length]))
        for i in (2, 4):
            claim = HISTORY[i]
            self.assertFalse(valid(*HISTORY[:i], replace(claim, at=claim.at-1)))
            self.assertTrue(valid(*HISTORY[:i], replace(claim, at=claim.at+1)))
        self.assertFalse(valid(*HISTORY[:-1], replace(F3, after=Q2)))
        self.assertFalse(valid(*HISTORY, replace(C1, tx="four", at=9_000_000)))
        self.assertFalse(valid(C1, F1, replace(C3, before=Q1)))
        self.assertFalse(valid(C1, replace(F1, after=TASK)))

    def test_rollback_preserves_attempts_and_writes_nothing(self):
        rb = step("rb", C2.at, "rollback", Q1, Q1)
        self.assertTrue(valid(C1, F1, rb, C2))
        for bad in (replace(rb, after=R2), replace(rb, event=("rb", "task.running", TASK[0])),
                    replace(rb, at=rb.at-1), replace(rb, eligible=False)):
            self.assertFalse(valid(C1, F1, bad))
        self.assertFalse(valid(C1, F1, rb, rb))

    def test_transaction_actor_order_and_event(self):
        for tx in ("", LOSS.transaction, SCAN.transaction, REPEAT.transaction):
            self.assertFalse(valid(step(tx, 60, "claim", TASK, R1)))
        for event in ((), ("other", "task.running", TASK[0]), ("a", "task.queued", TASK[0]),
                      ("a", "task.running", "other")):
            self.assertFalse(valid(replace(C1, event=event)))
        self.assertFalse(valid(C1, step("a", 61, "failure", R1, Q1)))
        self.assertFalse(valid(C1, replace(F1, actor="other")))
        self.assertFalse(valid(C1, replace(F1, at=59)))
        self.assertFalse(valid(replace(C1, eligible=False)))
        self.assertFalse(valid(F1))
        self.assertFalse(valid(C1, replace(F1, action="unknown")))
        self.assertFalse(valid(C1, replace(F1, event=())))
        self.assertFalse(valid(C1, replace(C2, before=R1)))

    def test_restart_requires_independent_bound_facts(self):
        self.assertTrue(valid(C1, RESTART))
        for bad in (None, replace(VIEW, claim_tx="old"), replace(VIEW, task=R2),
                    replace(VIEW, reader="worker"), replace(VIEW, reader=""),
                    replace(VIEW, fenced_at=59), replace(VIEW, observed_at=60),
                    replace(VIEW, observed_at=64), replace(VIEW, result="unverified")):
            self.assertFalse(valid(C1, replace(RESTART, recovery=bad)))
        self.assertFalse(valid(C1, replace(RESTART, actor="worker")))
        self.assertFalse(valid(C1, replace(RESTART, recovery=replace(VIEW, retry_at=C1.at-1))))
        self.assertFalse(valid(C1, replace(RESTART, after=TASK)))
        self.assertFalse(valid(C1, RESTART, C2))

    def test_recovery_retry_has_its_own_verified_boundary(self):
        for i in (0, 2):
            claim, failure, following = HISTORY[i:i+3]
            view = Recovery(claim.tx, claim.after, claim.at, "independent", failure.at,
                            "failed_without_grade", following.at)
            restart = replace(failure, action="restart", actor="other", recovery=view)
            prefix = HISTORY[:i+1] + (restart,)
            self.assertTrue(valid(*prefix, following))
            self.assertFalse(valid(*prefix, replace(following, at=following.at-1)))
            minimum = claim.at + (1_000_000 if i == 0 else 3_000_000)
            for boundary in (claim.at, minimum-1, minimum, following.at, None):
                with self.subTest(claim=claim.tx, boundary=boundary):
                    recovery = replace(restart, recovery=replace(view, retry_at=boundary))
                    actual = valid(*HISTORY[:i+1], recovery, following)
                    self.assertEqual(actual, boundary is not None and boundary >= minimum)
        exhausted = Recovery(C3.tx, R3, C3.at, "reader", C3.at, "failed_without_grade", None)
        final = replace(F3, action="restart", actor="other", recovery=exhausted)
        self.assertTrue(valid(*HISTORY[:-1], final))
        self.assertFalse(valid(*HISTORY[:-1], replace(final, recovery=replace(exhausted, retry_at=F3.at))))
        self.assertFalse(valid(*HISTORY[:-1], step("re", F3.at, "restart", R3, Q2, "other", exhausted)))

    def test_unresolved_or_evaluated_never_grants_retry(self):
        for outcome in ("unknown", "evaluated"):
            view = replace(VIEW, result=outcome)
            read = step("re", 63, "restart", R1, R1, "other", view)
            self.assertTrue(valid(C1, read))
            self.assertFalse(valid(C1, read, C2))
            self.assertFalse(valid(C1, replace(RESTART, recovery=view)))
            self.assertFalse(valid(C1, replace(read, event=RESTART.event)))
        held = step("hold", 61, "isolate", R1, R1)
        self.assertTrue(valid(C1, held))
        self.assertFalse(valid(C1, held, F1))
        self.assertFalse(valid(C1, replace(held, after=Q1)))
        self.assertFalse(valid(C1, replace(held, event=RESTART.event)))

    def test_terminal_and_cancellation_counts(self):
        for i, prefix in enumerate(((), (C1,), HISTORY[:3], HISTORY[:5])):
            before = prefix[-1].after if prefix else TASK
            cancelled = step("can", 6_000_000, "cancel", before, task("cancelled", i))
            self.assertTrue(valid(*prefix, cancelled))
            self.assertFalse(valid(*prefix, replace(cancelled, after=task("cancelled", (i+1) % 4))))
        self.assertTrue(valid(C1, F1, step("can", 62, "cancel", Q1, task("cancelled", 1))))
        timeout = step("t", C1.at+30_000_000, "timeout", R1, task("failed", 1))
        self.assertFalse(valid(C1, replace(timeout, at=timeout.at-1)))
        for terminal in (timeout, step("ok", 61, "success", R1, task("succeeded", 1)),
                         step("stop", 62, "cancel", R1, task("cancelled", 1))):
            self.assertTrue(valid(C1, terminal))
            self.assertFalse(valid(C1, terminal, step("again", terminal.at, "claim", terminal.after, R2)))

    def test_strict_types_and_binding_before_comparison(self):
        class Alias(str):
            def __eq__(self, other):
                raise AssertionError("unexpected comparison")

            __ne__ = __eq__

        for i in range(10):
            for field, value in (("before", TASK), ("after", R1)):
                altered = swap(value, i, "other" if i < 7 else value[i]+1)
                self.assertFalse(valid(replace(C1, **{field: altered})))
        for bad in (replace(C1, tx=Alias("a")), replace(C1, eligible=1), replace(C1, at=60.0),
                    replace(C1, action="other"), replace(C1, recovery=VIEW),
                    replace(C1, event=swap(C1.event, 1, Alias("task.running"))),
                    replace(C1, before=swap(TASK, 0, Alias(TASK[0]))),
                    replace(C1, after=task("running", True)), object.__new__(Attempt)):
            self.assertFalse(valid(bad))
        for bad in (replace(VIEW, fenced_at=True), replace(VIEW, retry_at=False),
                    replace(VIEW, result=Alias("unknown")), object.__new__(Recovery)):
            self.assertFalse(valid(C1, replace(RESTART, recovery=bad)))
        self.assertFalse(matches_attempts(LOSS, (SCAN,), [C1]))

    def test_immutable_no_output(self):
        args = LOSS, (SCAN,), (C1, RESTART)
        copy = deepcopy(args)
        out = io.StringIO()
        with redirect_stderr(out), redirect_stdout(out), self.assertNoLogs():
            self.assertTrue(matches_attempts(*args))
            self.assertFalse(valid(replace(C1, actor="")))
        self.assertEqual(args, copy)
        self.assertEqual(out.getvalue(), "")
        self.assertNotIn(TASK[0], repr(RESTART))
        self.assertNotIn(TASK[0], repr(VIEW))
        with self.assertRaises(FrozenInstanceError):
            C1.at = 1

    def test_watchdog_deadline_for_ordinary_results(self):
        deadline = C1.at + 30_000_000
        for action, after in (("success", task("succeeded", 1)), ("failure", Q1),
                              ("timeout", task("failed", 1))):
            for delta in (-1, 0, 1):
                with self.subTest(action=action, delta=delta):
                    outcome = step("end", deadline + delta, action, R1, after)
                    self.assertEqual(valid(C1, outcome), delta >= 0 if action == "timeout" else delta < 0)
        observed = replace(VIEW, observed_at=deadline + 1, result="unknown")
        held = step("re", deadline + 1, "restart", R1, R1, "other", observed)
        self.assertTrue(valid(C1, held))
        self.assertFalse(valid(C1, replace(held, after=task("failed", 1))))
