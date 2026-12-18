"""Synthetic disconnect observations, phase2 §3.10.1."""

import unittest

from runtime_disconnect_evidence import matches_http_discard, matches_ws_unknown


BINDING = ("session", "box", "generation", "student", "account", "member")


def rows(*steps):
    return tuple((BINDING, tuple(step.split())) for step in steps)


class DisconnectTests(unittest.TestCase):
    def test_discard_before_commit(self):
        history = rows("buffered r c response", "disconnected r c", "discarded r c response")
        target = ("r", "c", "response")
        self.assertTrue(matches_http_discard(BINDING, target, history))
        for bad in (history[:-1], history[::-1], history[:1] + rows("commit_sent r") + history[1:],
                    history + rows("lookup r"), history + rows("send c response"),
                    history[:2] + rows("discarded r c other"), list(history), (None,) + history[1:]):
            self.assertFalse(matches_http_discard(BINDING, target, bad))
        for wrong in (("r", "other", "response"), ("r", "c", ""), None):
            self.assertFalse(matches_http_discard(BINDING, wrong, history))

    def test_unknown_terminal_closes_and_refuses_same_ticket(self):
        target = ("r", "c", "ticket", "n", "tx1", "tx2", "tx3")
        history = rows("nonce_committed r n tx1", "ticket_consumed r ticket tx2", "attached r c ticket",
                       "commit_unknown r c tx3", "closed r c", "reentry_denied ticket tx2")

        def valid(trace=history, expected=target, retained=("nonce", "ticket"), durable=None, events=None,
                  transaction=("execute", "unknown")):
            return matches_ws_unknown(BINDING, expected, trace, retained, durable, events, transaction)

        self.assertTrue(valid())
        for i, (_, step) in enumerate(history):
            self.assertFalse(valid(history[:i] + history[i+1:]))
            stale = BINDING[:2] + ("old",) + BINDING[3:]
            self.assertFalse(valid(history[:i] + ((stale, step),) + history[i+1:]))
        for bad in ("reentry_denied other tx2", "reentry_denied ticket tx1", "reentry_allowed ticket tx2"):
            self.assertFalse(valid(history[:-1] + rows(bad)))
        for step in ("lookup r", "notify tx3", "execute r", "reopen c", "send c response"):
            self.assertFalse(valid(history + rows(step)))
        for tx in ("tx1", "tx2"):
            bad = history[:3] + rows("commit_unknown r c " + tx) + history[4:]
            self.assertFalse(valid(bad, target[:-1] + (tx,)))
        self.assertFalse(valid(expected=list(target)))
        self.assertFalse(valid(retained=("nonce",)))
        self.assertFalse(valid(durable=(), events=()))
        self.assertFalse(valid(durable=("active",), events=("session.activated",)))
        for terminal in ("rollback", "confirmed"):
            self.assertFalse(valid(transaction=("execute", terminal)))
