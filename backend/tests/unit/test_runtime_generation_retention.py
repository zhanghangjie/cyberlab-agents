"""§5.7.2 synthetic successor isolation during cleanup of expired protocol rows."""

import unittest
from dataclasses import replace

from runtime_activation_evidence import Access
from runtime_generation_retention import GenerationView, matches_generation_retention
from test_runtime_retention_evidence import CLOSED, OWNER, PENDING, PLAN, READ, ROWS, TARGET


CURRENT = ("s2", "box2", "g2") + OWNER[3:]


def scenario(binding=CURRENT, request="h3", reference="ref3", transaction="tx3", nonce="n3"):
    session, box = binding[:2]
    history = ((transaction, "running", box), (transaction, "active", session),
               (transaction, "sandbox.running", box), (transaction, "session.activated", "range"))
    writes = ((transaction, "consume", reference),) + history + ((transaction, "result", request),)
    access = Access("range", request, binding, binding, binding, binding, "range_proxy", "isolated_sm_validator",
                    nonce, 135, 140, 140, "nc3", "", "", 200, 200, 200, 195, "complete_2xx",
                    (transaction, request, binding, reference, "range"), reference, 145, 150,
                    transaction, "first", writes, "confirmed_once")
    remaining = (("proof", reference), ("preparation", request))
    return access, tuple(GenerationView(row.at, binding, "new", history, remaining,
                                        ("denied", "h1", "old", *OWNER)) for row in ROWS)


def valid(access, views, credentials=("old", "new"), rows=ROWS):
    return matches_generation_retention(OWNER, PENDING, TARGET, 160, replace(READ, releases=0),
                                        CLOSED, PLAN, PLAN, rows, access, credentials, views)


class GenerationRetentionTests(unittest.TestCase):
    def test_independent_admission_required(self):
        access, views = scenario()
        self.assertTrue(valid(access, views))
        for at in (135, 136, 152):
            lookup = replace(READ, checked_at=at, releases=0)
            self.assertEqual(matches_generation_retention(OWNER, PENDING, TARGET, 160, lookup, CLOSED, PLAN, PLAN,
                                                          ROWS, access, ("old", "new"), views), at == 135)
        for i, wrong in enumerate((*OWNER[:3], "another_owner")):
            self.assertFalse(valid(*scenario(binding=CURRENT[:i] + (wrong,) + CURRENT[i+1:])))
        for patch in (dict(request="h1"), dict(reference="ref1"), dict(transaction="tx1"), dict(nonce="fresh")):
            self.assertFalse(valid(*scenario(**patch)))
        for labels in (("new", "new"), ("old", "old"), ("old", "other"), ("other", "new"), None):
            self.assertFalse(valid(access, views, labels))
        self.assertFalse(valid(access, views, rows=ROWS[:-1]))
        self.assertFalse(valid(replace(access, proof_exp=181), views))

    def test_each_old_cleanup_step_preserves_current_generation(self):
        access, views = scenario()
        for i, row in enumerate(views):
            self.assertFalse(valid(access, views[:i] + views[i+1:]))
            for patch in (dict(at=row.at + 1), dict(at=float(row.at)), dict(binding=OWNER), dict(credential="old"),
                          dict(history=CLOSED.history), dict(history=row.history[:-1]), dict(history=row.history[::-1]),
                          dict(remaining=()), dict(remaining=ROWS[0].remaining), dict(remaining=([],)),
                          dict(refusal=("accepted",) + row.refusal[1:]), dict(refusal=("denied", "h3", "old", *OWNER)),
                          dict(refusal=("denied", "h1", "old", *CURRENT)), dict(writes=("commit",)), dict(sends=("r",))):
                changed = views[:i] + (replace(row, **patch),) + views[i+1:]
                self.assertFalse(valid(access, changed))
