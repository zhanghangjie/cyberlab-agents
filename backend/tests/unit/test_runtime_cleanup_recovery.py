"""Synthetic concurrent cleanup and rollback observations, phase2:1140,2676."""

import unittest
from dataclasses import replace

from runtime_cleanup_recovery import Observation, matches_cleanup_recovery
from test_runtime_activation_evidence import BACK
from test_runtime_retention_evidence import CLOSED, END, MID, OWNER, PENDING, PLAN, READ, START, TARGET


STEPS = (("a", "start"), ("b", "compete"), ("a", "interrupted"),
         ("reader1", "committed"), ("reader2", "committed"), ("b", "finish"),
         ("reader1", "committed"), ("reader2", "committed"))


def scenario(end=175, delete=181):
    timeline = BACK.timeline[:-5] + tuple((name, t + 70) for name, t in BACK.timeline[-5:])
    rollback = replace(BACK, timeline=timeline, rollback_window_end=end, replay_preserved_until=220)
    mid = replace(MID, at=delete)
    final = replace(END, at=delete + 2)
    rows = (START, replace(START, at=end), mid, replace(mid, action=()),
            replace(mid, at=delete + 1, action=()), final, replace(final, action=()),
            replace(final, at=delete + 3, action=()))
    return rollback, tuple(Observation(a, s, "h1", end, row) for (a, s), row in zip(STEPS, rows))


def valid(rollback, observations, end=175):
    return matches_cleanup_recovery(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                                    CLOSED, PLAN, PLAN, rollback, end, observations)


class CleanupRecoveryTests(unittest.TestCase):
    def test_rollback_never_shortens_signature_window(self):
        for end in (175, 180, 190):
            cutoff = max(end, 180)
            for at in (cutoff - 1, cutoff, cutoff + 1):
                self.assertEqual(valid(*scenario(end, at), end), at > cutoff)
        rollback, rows = scenario()
        self.assertFalse(valid(rollback, rows, 174))
        for change in (dict(replay_preserved_until=180), dict(old_writer="enabled"),
                       dict(outcome="open"), dict(rollback_window_end=174)):
            self.assertFalse(valid(replace(rollback, **change), rows))

    def test_restart_requires_stable_committed_reads(self):
        rollback, rows = scenario()
        for i, row in enumerate(rows):
            def check(changed):
                return valid(rollback, rows[:i] + (changed,) + rows[i+1:])

            self.assertFalse(valid(rollback, rows[:i] + rows[i+1:]))
            for change in (dict(actor="other"), dict(step="uncommitted"), dict(request="other"),
                           dict(channel="open"), dict(rollback_end=175.0), dict(snapshot=None)):
                self.assertFalse(check(replace(row, **change)))
            snap = row.snapshot
            for change in (dict(usable=True), dict(binding=OWNER[:2] + ("old",) + OWNER[3:]),
                           dict(retained=()), dict(history=snap.history[:-1]), dict(at=159)):
                self.assertFalse(check(replace(row, snapshot=replace(snap, **change))))
            if i in (3, 4, 6, 7):
                for change in (dict(action=MID.action), dict(action=END.action),
                               dict(remaining=START.remaining), dict(at=182.0)):
                    self.assertFalse(check(replace(row, snapshot=replace(snap, **change))))
                self.assertFalse(check(replace(row, snapshot=rows[i-1].snapshot)))
        self.assertFalse(valid(rollback, rows + rows[-1:]))

    def test_atomic_cleanup_distinguishes_closed_unknown_from_known_outcomes(self):
        from runtime_cleanup_recovery import CleanupAttempt, matches_atomic_cleanup

        rollback, rows = scenario()
        done = rows[-2:]
        intact = tuple(replace(o, snapshot=replace(o.snapshot, remaining=START.remaining)) for o in done)
        trace = ("interrupted", "closed", "writes_stopped", "pending_denied")
        base = CleanupAttempt("h1", "cleanup", 181, (MID.action, END.action), "unknown", trace)

        def valid(expected, reads, attempt=None, start=rows[0], back=rollback):
            attempt = replace(base, outcome=expected) if attempt is None else attempt
            return matches_atomic_cleanup(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                                          CLOSED, PLAN, PLAN, back, 175, start, attempt, reads, expected)

        for expected, reads in (("committed", done), ("aborted", intact), ("unknown", (None, None))):
            attempt = replace(base, outcome=expected)
            self.assertTrue(valid(expected, reads))
            for patch in (dict(request="other"), dict(transaction=" "), dict(transaction=PENDING.transaction),
                          dict(transaction=READ.nonce_commit), dict(transaction=PENDING.nonce_commit),
                          dict(at=180), dict(at=181.0), dict(attempted=base.attempted[::-1]),
                          dict(attempted=(MID.action,)), dict(attempted=base.attempted + (END.action,)),
                          dict(trace=trace[:-1]), dict(trace=trace + ("open",)), dict(trace=trace + ("delete",)),
                          dict(trace=list(trace)), dict(outcome="success")):
                self.assertFalse(valid(expected, reads, replace(attempt, **patch)))
            for other in ("committed", "aborted", "unknown"):
                if expected != other:
                    self.assertFalse(valid(expected, reads, replace(attempt, outcome=other)))
            self.assertFalse(valid(expected, reads, start=None))
            self.assertFalse(valid(expected, reads, start=replace(rows[0], channel="open")))
            self.assertFalse(valid(expected, reads, back=replace(rollback, replay_preserved_until=180)))
            for bad in (None, list(reads), reads[:1], reads + reads):
                self.assertFalse(valid(expected, bad))

        for pair in ((None, None), (done[0], None), (None, intact[1]),
                     (intact[0], done[1]), (done[0], intact[1])):
            self.assertTrue(valid("unknown", pair))
            for expected in ("committed", "aborted"):
                self.assertFalse(valid(expected, pair))
        self.assertFalse(valid("committed", intact))
        self.assertFalse(valid("aborted", done))

        for expected, reads in (("committed", done), ("aborted", intact), ("unknown", done)):
            first, second = reads
            snap = second.snapshot
            for patch in (dict(actor="reader1"), dict(channel="open"), dict(request="other"),
                          dict(step="cache"), dict(rollback_end=175.0), dict(snapshot=first.snapshot)):
                self.assertFalse(valid(expected, (first, replace(second, **patch))))
            for patch in (dict(at=180), dict(at=182), dict(at=184.0), dict(action=END.action),
                          dict(usable=0), dict(usable=True), dict(retained=("ticket_spent",)),
                          dict(binding=OWNER[:2] + ("stale",) + OWNER[3:]), dict(history=snap.history[:-1]),
                          dict(remaining=MID.remaining), dict(remaining=(["proof", "ref1"],))):
                bad = replace(second, snapshot=replace(snap, **patch))
                self.assertFalse(valid(expected, (first, bad)))

        self.assertFalse(valid("unknown", done, back=replace(rollback, old_writer="enabled")))
        partial = replace(rows[0], snapshot=replace(START, remaining=MID.remaining))
        self.assertFalse(valid("unknown", done, start=partial))
        for plan in (PLAN[:-1], PLAN[:2] + (("result", "fresh", 161),)):
            self.assertFalse(matches_atomic_cleanup(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                                                    CLOSED, plan, plan, rollback, 175, rows[0], base, done, "unknown"))
