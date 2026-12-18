"""Phase2:1140, 2608, 2621. Synthetic cleanup observations only."""

import unittest
from dataclasses import replace

from runtime_activation_recovery import ExpiryClosure
from runtime_retention_evidence import Retention, matches_retention
from test_runtime_activation_recovery import OWNER, PENDING, READ


TARGET = ("c", "r")
CLOSED = ExpiryClosure("h1", TARGET, 160, ("verified", "expired", "discarded", "closed", "history_read"),
                       (), 0, (), 160, OWNER, PENDING.writes[1:5])
PLAN = (("prepare", "prep", 100), ("commit", "n1", 110), ("result", "fresh", 150))
PROOF, PREP = ("proof", "ref1"), ("preparation", "h1")
START = Retention(160, OWNER, CLOSED.history, ("ticket_spent", "ledger_unchanged"), (), (PROOF, PREP), False)
MID = replace(START, at=181, action=PROOF, remaining=(PREP,))
END = replace(START, at=181, action=PREP, remaining=())
ROWS = (START, MID, END)


def valid(rows=ROWS, plan=PLAN, messages=PLAN):
    return matches_retention(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                             CLOSED, plan, messages, rows)


class RetentionTests(unittest.TestCase):
    def test_inclusive_latest_window(self):
        for signed in (100, 129, 130, 150, 160):
            plan = PLAN[:2] + (("result", "fresh", signed),)
            cutoff = max(160, signed + 30)
            for at in (cutoff - 1, cutoff, cutoff + 1, cutoff + 50):
                rows = (START, replace(MID, at=at), replace(END, at=at))
                self.assertEqual(valid(rows, plan, plan), at > cutoff)
        for i, (op, nonce, signed) in enumerate(PLAN):
            for bad in ((), ((op, nonce, signed - 1),), ((op, nonce, float(signed)),), (PLAN[0], PLAN[i])):
                self.assertFalse(valid(messages=PLAN[:i] + bad + PLAN[i+1:]))
            for row in ((op, nonce, float(signed)), (op, nonce, 200), (op, "n1" if i != 1 else "prep", signed)):
                wrong = PLAN[:i] + (row,) + PLAN[i+1:]
                self.assertFalse(valid(plan=wrong, messages=wrong))

    def test_deletion_order_and_durable_facts(self):
        self.assertTrue(valid())
        for rows in (None, list(ROWS), ROWS[:-1], ROWS[::-1], (START, END, MID),
                     (START, MID, replace(END, at=180)), (START, MID, replace(END, remaining=(PREP,))),
                     (START, replace(MID, action=PREP, remaining=(PROOF,)), replace(END, action=PROOF))):
            self.assertFalse(valid(rows))
        for i, row in enumerate(ROWS):
            for patch in (dict(usable=True), dict(usable=0), dict(at=float(row.at)), dict(binding=OWNER[::-1]),
                          dict(action=("ticket", "other")), dict(remaining=(["proof", "ref1"],)),
                          dict(retained=("ticket_spent",)), dict(retained=("restored", "ledger_unchanged")),
                          dict(history=row.history[:-1]), dict(history=row.history + (PENDING.writes[-1],)),
                          dict(history=(PENDING.writes[0],) + row.history[1:]), dict(history=row.history[::-1])):
                self.assertFalse(valid(ROWS[:i] + (replace(row, **patch),) + ROWS[i+1:]))

    def test_cleanup_cannot_repair_invalid_closure(self):
        bad = replace(CLOSED, sends=(TARGET,))
        self.assertFalse(matches_retention(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                                           bad, PLAN, PLAN, ROWS))

    def test_every_result_window_delays_cleanup(self):
        from runtime_retention_evidence import matches_repeated_retention

        first = replace(READ, releases=0)
        last = replace(first, nonce="last", nonce_commit="query2", checked_at=135)
        plan = PLAN + (("result", "last", 125),)
        limits = (("fresh", "read_nonce", 130, 131, 131), ("last", "query2", 135, 210, 200))

        def check(reads=(first, last), expected=plan, messages=plan, rows=ROWS, clocks=limits):
            return matches_repeated_retention(OWNER, PENDING, TARGET, 160, reads, CLOSED,
                                              expected, messages, rows, clocks)

        # First window ends at 180. Last window ends at 155, original expiry at 160.
        self.assertTrue(check())
        for at in (161, 179, 180):
            self.assertFalse(check(rows=(START, replace(MID, at=at), END)))
        for bad in (plan[:-1], plan[:2] + plan[2:][::-1], plan + plan[-1:], list(plan)):
            self.assertFalse(check(messages=bad))
            self.assertFalse(check(expected=bad))
        for bad in ((), (first,), (first, None), (last, first), list((first, last))):
            self.assertFalse(check(reads=bad))
        reverse = plan[:2] + plan[2:][::-1]
        self.assertFalse(check((last, first), reverse, reverse, clocks=limits[::-1]))
        for signed in (104, 166):
            bad = PLAN + (("result", "last", signed),)
            self.assertFalse(check(expected=bad, messages=bad, rows=(START, replace(MID, at=220),
                                                                    replace(END, at=220))))
        for bad in (limits[::-1], limits[:-1], list(limits), (None, limits[1])):
            self.assertFalse(check(clocks=bad))
        for i, limit in enumerate(limits):
            for j, value in enumerate(("other", "other_tx", 130.0, limit[2], limit[2])):
                bad = limit[:j] + (value,) + limit[j+1:]
                self.assertFalse(check(clocks=limits[:i] + (bad,) + limits[i+1:]))
        for nonce, tx in ((first.nonce, "query2"), ("last", first.nonce_commit)):
            collision = replace(last, nonce=nonce, nonce_commit=tx)
            duplicate = PLAN + (("result", nonce, 125),)
            clocks = (limits[0], (nonce, tx, 135, 210, 200))
            self.assertFalse(check((first, collision), duplicate, duplicate, clocks=clocks))
        for bad in (replace(first, releases=1), replace(first, authorized=False)):
            self.assertFalse(check((bad, last)))
