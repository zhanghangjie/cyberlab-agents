"""US-017, phase2 §2.5, §3.10.1 and §5.4. Synthetic caller observations."""

import unittest

from runtime_event_outcome import matches_outcome


CASES = (
    ("class", (), ("class_change",), (("class.admin_mutation", 1),), ("business", "first_event")),
    ("activation", ("nonce", "ticket"), ("consume", "running", "active", "result"),
     (("sandbox.running", 1), ("session.activated", 8)), ("row_count", "first_event", "second_event", "result")),
)


class EventOutcomeTests(unittest.TestCase):
    def test_unknown_does_not_resolve_or_notify(self):
        for plan, retained, effects, events, _ in CASES:
            args = (plan, "unknown", retained)
            trace = ("execute", "unknown")
            self.assertTrue(matches_outcome(*args, None, None, trace))
            for rows in (((), ()), (effects, events), (None, events), (effects, None)):
                self.assertFalse(matches_outcome(*args, *rows, trace))
            for tail in ("rollback", "confirmed", "execute", (1, "notified")):
                self.assertFalse(matches_outcome(*args, None, None, trace + (tail,)))

    def test_rollback_at_each_fault(self):
        for plan, retained, effects, events, faults in CASES:
            for fault in faults:
                args = (plan, fault, retained)
                trace = ("execute", fault, "rollback")
                self.assertTrue(matches_outcome(*args, (), (), trace))
                for row in effects:
                    self.assertFalse(matches_outcome(*args, (row,), (), trace))
                for event in events:
                    self.assertFalse(matches_outcome(*args, (), (event,), trace))
                for bad in (trace + ((1, "missed"),), ("execute", "other", "rollback"), trace + ("execute",)):
                    self.assertFalse(matches_outcome(*args, (), (), bad))
                for removed in retained:
                    left = tuple(x for x in retained if x != removed)
                    self.assertFalse(matches_outcome(plan, fault, left, (), (), trace))

    def test_confirmed_notifications_and_no_replay(self):
        for plan, retained, effects, events, _ in CASES:
            args = (plan, "none", retained)
            for status in ("missed", "notified"):
                notices = tuple((seq, status) for _, seq in events)
                trace = ("execute", "confirmed") + notices
                self.assertTrue(matches_outcome(*args, effects, events, trace))
                for bad in (trace + ("execute",), trace + notices, trace[:-1], trace[:1] + notices + trace[1:2],
                            trace[:2] + ((2, status),) + notices[1:], trace[:2] + ((True, status),) + notices[1:]):
                    self.assertFalse(matches_outcome(*args, effects, events, bad))
                self.assertFalse(matches_outcome(*args, effects[:-1], events, trace))
                self.assertFalse(matches_outcome(*args, effects, events[:-1], trace))
                self.assertFalse(matches_outcome(*args, effects, ((events[0][0], True),) + events[1:], trace))
                if len(events) == 2:
                    self.assertFalse(matches_outcome(*args, effects, events[::-1], trace))
                    self.assertFalse(matches_outcome(*args, effects, (events[0], (events[1][0], 1)), trace))
