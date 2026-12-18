"""§3.10.1 replay across replica changes, restarts and uncertain clocks."""

import unittest
from dataclasses import replace

from runtime_restart_replay import Replay, matches_restart_replay


KEY = ("range_proxy", "nonce", "commit", 100, 70)
DENY = ("SM_NONCE_REPLAY",)
LATE = ("SM_TIMESTAMP_SKEW",)


class ReplayTests(unittest.TestCase):
    def test_original_signature_window_across_restarts(self):
        plan = (("a", 0, 70, "verified"), ("a", 1, 129, "verified"), ("b", 0, 130, "verified"),
                ("a", 2, 130, "verified"), ("b", 1, 131, "verified"), ("a", 3, 132, "verified"))
        rows = tuple(Replay(s, KEY, True, DENY) for s in plan[:4]) + (
            Replay(plan[4], KEY, True, LATE), Replay(plan[5], KEY, False, LATE))
        self.assertTrue(matches_restart_replay(KEY, plan, rows))
        for at in (69, 70, 130, 131, 130.0, True):
            key = KEY[:4] + (at,)
            self.assertEqual(matches_restart_replay(key, plan[2:3], (replace(rows[2], reservation=key),)),
                             type(at) is int and 70 <= at <= 130)
        for i, row in enumerate(rows):
            self.assertFalse(matches_restart_replay(KEY, plan, rows[:i] + rows[i+1:]))
            for patch in (dict(writes=("commit",)), dict(sends=("response",)), dict(retained=1),
                          dict(trace=("accepted",)), dict(trace=LATE if i < 4 else DENY),
                          dict(reservation=KEY[:3] + (101, 71)), dict(reservation=("other",) + KEY[1:]),
                          dict(reservation=(KEY[0], "other") + KEY[2:]), dict(step=list(row.step))):
                self.assertFalse(matches_restart_replay(KEY, plan, rows[:i] + (replace(row, **patch),) + rows[i+1:]))
            if i < 4:
                early = rows[:i] + (replace(row, retained=False),) + rows[i+1:]
                self.assertFalse(matches_restart_replay(KEY, plan, early))
        for step in (("a", 0, 130, "verified"), ("a", 2, 129, "verified"), ("a", 2, 130, "other")):
            wrong = rows[:3] + (replace(rows[3], step=step),)
            self.assertFalse(matches_restart_replay(KEY, plan[:3] + (step,), wrong))
        self.assertFalse(matches_restart_replay(KEY, plan, rows[:4] + (replace(rows[4], retained=False),
                                                                        replace(rows[5], retained=True))))

    def test_uncertain_clock_and_unrecoverable_state(self):
        closed = ("closed", "pending_denied", "denied")
        for reason in ("clock_unknown", "window_unknown"):
            plan = (("a", 1, 999, reason), ("b", 2, 110, "unrecoverable"), ("a", 3, 120, "verified"))
            rows = (Replay(plan[0], KEY, True, ("disabled", "denied")),
                    Replay(plan[1], KEY, True, closed), Replay(plan[2], KEY, True, closed))
            self.assertTrue(matches_restart_replay(KEY, plan, rows))
            for i in range(3):
                for trace in (DENY, ("accepted",), ("closed",), ("closed", "pending_denied", "reopen")):
                    wrong = rows[:i] + (replace(rows[i], trace=trace),) + rows[i+1:]
                    self.assertFalse(matches_restart_replay(KEY, plan, wrong))
            self.assertFalse(matches_restart_replay(KEY, plan, (replace(rows[0], retained=False),) + rows[1:]))
            self.assertFalse(matches_restart_replay(KEY, (), ()))
