"""Synthetic authorization observations only, no runtime access."""

import unittest
from dataclasses import fields, replace

from runtime_revocation_evidence import Change, Snapshot, matches_revocation


START = Snapshot("a1", "m1", True, True)


def accepted(**overrides):
    evidence = dict(initial=START, changes=(), issued=START, locked=START, rechecked=START,
                    wait_started=1, lock_acquired=2, checked_at=3, expires_at=4)
    return matches_revocation(**(evidence | overrides))


class RevocationTests(unittest.TestCase):
    def test_revoke_restore_and_fresh_issue(self):
        for scope in ("account", "member"):
            denied = replace(START, **{scope: "v2", scope + "_allowed": False})
            restored = replace(START, **{scope: "v3"})
            revoke = Change(scope, "tx1", "tx1", START, denied)
            restore = Change(scope, "tx2", "tx2", denied, restored)
            fresh = dict(issued=restored, locked=restored, rechecked=restored)
            self.assertTrue(accepted(changes=(revoke, restore), **fresh))
            self.assertFalse(accepted(changes=(revoke,), issued=denied, locked=denied, rechecked=denied))
            for stage in fresh:
                self.assertFalse(accepted(changes=(revoke, restore), **(fresh | {stage: START})))
            self.assertFalse(accepted(changes=(revoke, replace(restore, after=START))))
            self.assertFalse(accepted(changes=(restore,), **fresh))
            for bad in (replace(revoke, version_tx="other"), replace(revoke, scope="unknown"),
                        replace(revoke, writer_tx="", version_tx=""), replace(revoke, after=START)):
                self.assertFalse(accepted(changes=(bad, restore), **fresh))
            unchanged = replace(denied, **{scope: getattr(START, scope)})
            self.assertFalse(accepted(changes=(replace(revoke, after=unchanged),
                                               replace(restore, before=unchanged)), **fresh))

    def test_mixed_chain_and_unrecorded_change(self):
        changed = replace(START, account="a2")
        final = replace(changed, member="m2")
        first = Change("account", "tx1", "tx1", START, changed)
        last = Change("member", "tx2", "tx2", changed, final)
        fresh = dict(issued=final, locked=final, rechecked=final)
        self.assertTrue(accepted(changes=(first, last), **fresh))
        self.assertFalse(accepted(changes=(replace(first, after=final),), **fresh))
        hidden = replace(changed, member_allowed=False)
        self.assertFalse(accepted(changes=(replace(first, after=hidden),
                                           replace(last, before=hidden)), **fresh))
        self.assertFalse(accepted(changes=(last, first), **fresh))

    def test_wait_requires_new_observation_before_expiry(self):
        self.assertTrue(accepted())
        self.assertTrue(accepted(wait_started=2))
        for key, value in dict(wait_started=3, lock_acquired=3, checked_at=2, expires_at=3,
                               rechecked=None, locked=None, issued=None).items():
            self.assertFalse(accepted(**{key: value}))
        self.assertFalse(accepted(lock_acquired=5, checked_at=6))
        self.assertFalse(accepted(rechecked=replace(START, account_allowed=False)))
        self.assertFalse(accepted(rechecked=replace(START, member_allowed=False)))

    def test_strict_types(self):
        for key in ("wait_started", "lock_acquired", "checked_at", "expires_at"):
            self.assertFalse(accepted(**{key: True}))
        for field in fields(START):
            bad = replace(START, **{field.name: 1})
            self.assertFalse(accepted(initial=bad, issued=bad, locked=bad, rechecked=bad))
        for changes in ([], (None,), (Change([], "tx", "tx", START, START),)):
            self.assertFalse(accepted(changes=changes))

    def test_independent_scenario_detects_missing_or_compressed_changes(self):
        from runtime_revocation_evidence import matches_revocation_scenario

        for scope in ("account", "member"):
            expected = ((scope, "tx1", False), (scope, "tx2", True))
            denied = replace(START, **{scope: "v2", scope + "_allowed": False})
            final = replace(START, **{scope: "v3"})
            first = Change(scope, "tx1", "tx1", START, denied)
            last = Change(scope, "tx2", "tx2", denied, final)
            history = (first, last)

            def check(plan, changes=history, tail=final, checked=3):
                return matches_revocation_scenario(plan, START, changes, tail, tail, tail, 1, 2, checked, 4)

            self.assertTrue(check(expected))
            self.assertTrue(check((), (), START))
            self.assertFalse(check(expected, (), START))
            compressed = (replace(last, before=START),)
            self.assertTrue(accepted(changes=compressed, issued=final, locked=final, rechecked=final))
            self.assertFalse(check(expected, compressed))
            self.assertFalse(check(expected, checked=4))
            self.assertFalse(check(expected, (replace(first, version_tx="wrong"), last)))
            self.assertFalse(check(expected, (first, replace(last, after=START)), START))
            self.assertFalse(check(expected, list(history)))
            for bad in (None, list(expected), (), expected[::-1], expected * 2,
                        (expected[0], expected[0])):
                self.assertFalse(check(bad))
            for step in (None, list(expected[0]), (scope, "tx1"), ("other", "tx1", False),
                         (scope, "other", False), (scope, "tx1", True), (scope, "tx1", 0),
                         ([], "tx1", False), (scope, None, False)):
                self.assertFalse(check((step, expected[1])))


    def test_revocation_commits_during_authorization_wait(self):
        from runtime_activation_recovery import Closure
        from runtime_revocation_evidence import matches_wait_revocation
        from test_runtime_activation_recovery import OWNER, PENDING, READ

        target = ("connection", "response")
        trace = ("commit_sent", "ack_lost", "lookup", "revoked", "closed")
        closed = Closure(PENDING.request, PENDING.transaction, target, "probe", "query_tx",
                         130, trace, READ.record, (), (), 0, 0)
        start = Snapshot(*OWNER[4:], True, True)
        denied = replace(start, account="a4", account_allowed=False)
        restored = replace(denied, account="a5", account_allowed=True)
        removed = replace(restored, member="m4", member_allowed=False)
        rejoined = replace(removed, member="m5", member_allowed=True)
        steps = (("account", "a", False), ("account", "b", True),
                 ("member", "c", False), ("member", "d", True))
        changes = (Change("account", "a", "a", start, denied), Change("account", "b", "b", denied, restored),
                   Change("member", "c", "c", restored, removed), Change("member", "d", "d", removed, rejoined))
        times = (122, 123, 124, 125)

        def check(**overrides):
            args = dict(binding=OWNER, pending=PENDING, original=target, deadline=160, closure=closed,
                        expected=steps, changes=changes, wait_started=121, committed_at=times,
                        lock_acquired=126, rechecked=rejoined)
            return matches_wait_revocation(**(args | overrides))

        for i, state in enumerate((denied, restored, removed, rejoined), 1):
            self.assertTrue(check(expected=steps[:i], changes=changes[:i], committed_at=times[:i], rechecked=state))
        for field, values in {
            "wait_started": (119, 122, 123), "lock_acquired": (124, 125, 130),
            "committed_at": (times[:-1], times[::-1], (122, 123, 123, 125), (122.0, 123, 124, 125)),
            "expected": (steps[::-1], steps[1:]), "changes": ((), changes[1:], changes[::-1]),
            "rechecked": (start, restored, removed, None), "deadline": (161, 160.0),
            "closure": (replace(closed, sends=(target,)), replace(closed, committed_record=None),
                        replace(closed, committed_record=replace(READ.record, writes=PENDING.writes[:-1]))),
        }.items():
            for bad in values:
                self.assertFalse(check(**{field: bad}))
        for tx in (PENDING.transaction, PENDING.nonce_commit, closed.nonce_commit, "b"):
            collision = replace(changes[0], writer_tx=tx, version_tx=tx)
            self.assertFalse(check(expected=(("account", tx, False),) + steps[1:],
                                   changes=(collision,) + changes[1:]))
        for bad in (replace(changes[0], version_tx="other"), replace(changes[0], before=START)):
            self.assertFalse(check(changes=(bad,) + changes[1:]))
        reused = replace(rejoined, member=start.member)
        self.assertFalse(check(changes=changes[:-1] + (replace(changes[-1], after=reused),), rechecked=reused))
        self.assertFalse(check(changes=(replace(changes[0], after=restored),), expected=(("account", "a", True),),
                               committed_at=(122,), rechecked=restored))
