"""Synthetic terminal-only retention and restart observations, phase2 §3.10.1."""

import unittest
from dataclasses import fields, replace

from runtime_terminal_retention import TerminalPlan, TerminalView, matches_terminal_retention
from test_runtime_activation_evidence import HTTP, OWNER, WS


PLAN = TerminalPlan("w2", "c", "ticket2", "ticket_tx2", 95, 112, 160, "n2", 109)
BEFORE = TerminalView(155, OWNER, ("ticket2", "ticket_tx2", 112), WS.writes[1:5], (),
                      ("terminal", "ref2", "ticket2", "c"), False)
PURGED = replace(BEFORE, at=156, action=("delete_proof", "ref2"), remaining=())
RESTART = replace(PURGED, at=157, action=("restart_reentry_denied", "ticket2", "ticket_tx2"))
VIEWS = (BEFORE, PURGED, RESTART)


def valid(views=VIEWS, plan=PLAN, access=WS):
    return matches_terminal_retention(OWNER, access, plan, views)


class TerminalRetentionTests(unittest.TestCase):
    def test_original_ticket_and_signed_window(self):
        self.assertTrue(valid())
        self.assertFalse(valid(access=HTTP))
        self.assertFalse(valid((BEFORE, replace(PURGED, at=155), RESTART)))
        for field in fields(PLAN):
            self.assertFalse(valid(plan=replace(PLAN, **{field.name: False})))
        for key, values in dict(request=("other",), connection=(" ", "other"), ticket_ref=("old",),
                                ticket_tx=("tx2",), issued_at=(94, 96), consumed_at=(110, 116, 112.0),
                                connection_end=(154,), nonce=("other",), signed_at=(110,)).items():
            for value in values:
                self.assertFalse(valid(plan=replace(PLAN, **{key: value})))
        plan = replace(PLAN, connection_end=130)
        access = replace(WS, proof_exp=130)
        # Connection expires before the ticket and the inclusive signature boundary (109 + 30).
        for at in (130, 138, 139, 140):
            views = (replace(BEFORE, at=130), replace(PURGED, at=at), RESTART)
            self.assertEqual(valid(views, plan, access), at > 139)

    def test_preserve_consumption_history_and_deny_reentry(self):
        for bad in (None, list(VIEWS), VIEWS[:-1], VIEWS[::-1], VIEWS + (RESTART,)):
            self.assertFalse(valid(bad))
        for i, view in enumerate(VIEWS):
            history = view.history
            for key, values in dict(at=(float(view.at),), usable=(True, 0),
                                    binding=(OWNER[:2] + ("old",) + OWNER[3:],),
                                    consumption=((), ("ticket2", "other", 112), ("ticket2", "ticket_tx2", 112.0)),
                                    action=(("delete_nonce",), ("delete_preparation",), ("reentry_allowed",),
                                            ("restart_reentry_denied", "old", "ticket_tx2")),
                                    remaining=(("terminal", "ref2", "ticket2", "other"), ("range",)),
                                    history=(history[:-1], history[::-1], history + (WS.writes[0],),
                                             (("other", "running", "sandbox"),) + history[1:])).items():
                for value in values:
                    changed = replace(view, **{key: value})
                    self.assertFalse(valid(VIEWS[:i] + (changed,) + VIEWS[i+1:]))
        self.assertFalse(valid((BEFORE, PURGED, replace(RESTART, remaining=BEFORE.remaining))))
