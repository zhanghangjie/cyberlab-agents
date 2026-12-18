"""Phase2 §3.10.1. Independent synthetic first-access result observations."""

import unittest
from dataclasses import fields, replace

from runtime_activation_recovery import Lookup, matches_recovered_release
from test_runtime_activation_evidence import HTTP, OWNER, WS


PENDING = replace(HTTP, delivery="withheld")
READ = Lookup("committed_result", replace(HTTP, delivery="withheld"), "fresh", "read_nonce",
              130, OWNER, True, True, True, True, True, (), 0, 1, 0)


LATER = replace(PENDING, lock_time=125, result_time=126, outcome="already_active",
                writes=PENDING.writes[:1] + PENDING.writes[-1:])
LATER_READ = replace(READ, record=replace(LATER))


class RecoveryTests(unittest.TestCase):
    def test_terminal_winner_and_independent_http_result(self):
        def accepted(winner=WS, pending=LATER, lookup=LATER_READ):
            return matches_recovered_release(OWNER, pending, lookup, winner=winner)

        self.assertTrue(accepted())
        for winner in (None, HTTP, replace(WS, delivery="withheld"), replace(WS, delivery="unknown"),
                       replace(WS, result_time=126), replace(WS, locked=OWNER[:2] + ("old",) + OWNER[3:]),
                       replace(WS, outcome="second_event_failed", writes=(), delivery="withheld")):
            self.assertFalse(accepted(winner))
        self.assertFalse(accepted(pending=PENDING, lookup=READ))
        self.assertFalse(accepted(lookup=READ))
        for patch in (dict(nonce=WS.nonce), dict(nonce_commit=WS.ticket_commit),
                      dict(nonce_commit=WS.transaction), dict(nonce_commit=WS.nonce_commit),
                      dict(writes=PENDING.writes), dict(writes=LATER.writes[:1]),
                      dict(writes=LATER.writes + PENDING.writes[3:5])):
            wrong = replace(LATER, **patch)
            self.assertFalse(accepted(pending=wrong, lookup=replace(LATER_READ, record=replace(wrong))))
        for nonce in (WS.nonce, HTTP.nonce):
            self.assertFalse(accepted(lookup=replace(LATER_READ, nonce=nonce)))
        for tx in (WS.nonce_commit, WS.ticket_commit, WS.transaction, HTTP.nonce_commit, HTTP.transaction):
            self.assertFalse(accepted(lookup=replace(LATER_READ, nonce_commit=tx)))


    def test_only_confirmed_independent_result(self):
        self.assertTrue(matches_recovered_release(OWNER, PENDING, READ))
        for source in ("notification", "unknown", "rolled_back", "function_return"):
            self.assertFalse(matches_recovered_release(OWNER, PENDING, replace(READ, source=source)))
        for bad in (None, PENDING, HTTP, replace(PENDING, delivery="unknown"),
                    replace(PENDING, outcome="second_event_failed", writes=()),
                    replace(PENDING, result_time=121), replace(PENDING, grace_end=169)):
            self.assertFalse(matches_recovered_release(OWNER, PENDING, replace(READ, record=bad)))
        malformed = replace(READ, record=replace(PENDING, result_time=120.0))
        self.assertFalse(matches_recovered_release(OWNER, PENDING, malformed))
        self.assertFalse(matches_recovered_release(OWNER, HTTP, READ))
        self.assertFalse(matches_recovered_release(OWNER, PENDING, None))
        for field in fields(READ):
            bad = replace(READ, **{field.name: 1.0})
            self.assertFalse(matches_recovered_release(OWNER, PENDING, bad))

    def test_no_partial_or_foreign_transaction_even_if_both_copies_agree(self):
        writes = PENDING.writes
        for i, (_, name, subject) in enumerate(writes):
            for patch in ((), (("other", name, subject),), (writes[i], writes[i])):
                partial = replace(PENDING, writes=writes[:i] + patch + writes[i+1:])
                bad = replace(READ, record=partial)
                self.assertFalse(matches_recovered_release(OWNER, PENDING, bad))
                self.assertFalse(matches_recovered_release(OWNER, replace(partial), bad))
        foreign = replace(PENDING, transaction="another", proof=("another",) + PENDING.proof[1:],
                          writes=tuple(("another", name, subject) for _, name, subject in writes))
        self.assertFalse(matches_recovered_release(OWNER, PENDING, replace(READ, record=foreign)))

    def test_recheck_at_release(self):
        for stamp in (120, 159):
            self.assertTrue(matches_recovered_release(OWNER, PENDING, replace(READ, checked_at=stamp)))
        for i in range(len(OWNER)):
            stale = OWNER[:i] + ("old",) + OWNER[i+1:]
            self.assertFalse(matches_recovered_release(OWNER, PENDING, replace(READ, current_binding=stale)))
            self.assertFalse(matches_recovered_release(stale, PENDING, READ))
        mutations = {
            "nonce": (" ", PENDING.nonce), "nonce_commit": ("", PENDING.nonce_commit, PENDING.transaction),
            "checked_at": (119, 160, 161), "authorized": (False,), "running_active": (False,),
            "ack_verified": (False,), "original_connection": (False,), "original_response": (False,),
            "business_writes": (PENDING.writes,), "upstream_retries": (1,), "releases": (0, 2, True),
            "early_notifications": (1,),
        }
        for field, values in mutations.items():
            for value in values:
                with self.subTest(field=field, value=value):
                    bad = replace(READ, **{field: value})
                    self.assertFalse(matches_recovered_release(OWNER, PENDING, bad))

    def test_release_history_across_competing_connections(self):
        from runtime_activation_recovery import matches_release_history

        original = ("conn", "response")
        rival = ("other", "response")
        plan = (("probe", "probe_tx", rival), ("fresh", "read_nonce", original))
        for pending, read, winner in ((PENDING, READ, None), (LATER, LATER_READ, WS)):
            probe = replace(read, nonce="probe", nonce_commit="probe_tx", releases=0)
            denied = (probe, rival, ())
            sent = (read, original, (original,))
            history = (denied, sent)

            def accepted(rows, steps=plan, origin=original):
                return matches_release_history(OWNER, pending, origin, steps, rows, winner=winner)

            self.assertTrue(accepted(history))
            self.assertTrue(accepted(history[::-1], plan[::-1]))
            for rows in (None, list(history), (None, sent), (denied,), (sent,), history[::-1],
                         (denied, sent, sent), (denied, (read, original, ())),
                         (denied, (read, original, (rival,))), (denied, (read, rival, (original,))),
                         (denied, (read, original, (("conn", "another"),))),
                         (denied, (read, original, (list(original),))),
                         (denied, (read, original, [original])), (denied, (read, list(original), (original,))),
                         (denied, (replace(read, releases=True), original, (original,))),
                         (denied, (replace(read, releases=0), original, ())),
                         (denied, (replace(read, releases=2), original, (original, original)))):
                self.assertFalse(accepted(rows))
            for bad in (None, list(plan), (None, plan[1]), (("probe", "probe_tx", list(rival)), plan[1])):
                self.assertFalse(accepted(history, bad))
            self.assertFalse(accepted(history, origin=rival))
            for key in ("original_connection", "original_response", "authorized", "ack_verified", "running_active"):
                closed = replace(probe, checked_at=129, **{key: False})
                self.assertFalse(accepted(((closed, rival, ()), sent)))
            for bad in (replace(probe, checked_at=131), replace(probe, source="unknown"),
                        replace(probe, current_binding=OWNER[:2] + ("old",) + OWNER[3:])):
                self.assertFalse(accepted(((bad, rival, ()), sent)))
            self.assertFalse(accepted((denied, (replace(read, checked_at=160), original, (original,)))))
            for nonce, tx in (("fresh", "probe_tx"), ("probe", "read_nonce")):
                collision = replace(probe, nonce=nonce, nonce_commit=tx)
                self.assertFalse(accepted(((collision, rival, ()), sent), ((nonce, tx, rival), plan[1])))
            for at in (129, 130):
                duplicate = replace(probe, checked_at=at, releases=1)
                self.assertTrue(matches_recovered_release(OWNER, pending, duplicate, winner=winner))
                self.assertFalse(accepted(((duplicate, original, (original,)), sent),
                                          (("probe", "probe_tx", original), plan[1])))
                self.assertFalse(accepted(((duplicate, rival, (rival,)), sent)))
                self.assertFalse(accepted(((duplicate, rival, (original,)),
                                           (replace(read, releases=0), original, ()))))

    def test_two_http_histories_with_interleaved_lookups(self):
        from runtime_activation_recovery import matches_release_history, matches_two_http_histories

        a, b = ("c1", "r1"), ("c2", "r2")

        def second(request="h3", ref="ref3", tx="tx3", nonce="n3", commit="nc3",
                   target=b, probe="probe3", probe_tx="probe_tx3"):
            pending = replace(LATER, request=request, transaction=tx, reference=ref, nonce=nonce,
                              nonce_commit=commit, proof=(tx, request, OWNER, ref, "range"),
                              writes=((tx, "consume", ref), (tx, "result", request)))
            read = replace(READ, record=replace(pending), nonce="fresh3", nonce_commit="read3")
            check = replace(read, checked_at=127, nonce=probe, nonce_commit=probe_tx, releases=0)
            plan = ((probe, probe_tx, a), ("fresh3", "read3", target))
            return pending, target, plan, ((check, a, ()), (read, target, (target,)))

        for pending, read, winner in ((PENDING, READ, None), (LATER, LATER_READ, WS)):
            # Request two completes at 130, before request one's verified send at 140.
            first = (pending, a, (("fresh", "read_nonce", a),),
                     ((replace(read, checked_at=140), a, (a,)),))
            right = second()

            def accepted(left=first, other=right):
                return matches_two_http_histories(OWNER, left, other, winner=winner)

            self.assertTrue(accepted())
            self.assertFalse(matches_two_http_histories(OWNER, first, right, winner=HTTP))
            self.assertFalse(matches_release_history(OWNER, *right, winner=HTTP))
            for bad in (None, list(first), first[:-1], first[:3] + ((),), first[:3] + (right[3],)):
                self.assertFalse(accepted(left=bad))
                self.assertFalse(accepted(other=bad))
            for collision in (dict(request=pending.request), dict(ref=pending.reference),
                              dict(nonce=pending.nonce), dict(nonce=read.nonce),
                              dict(probe=pending.nonce), dict(probe=read.nonce),
                              dict(target=("c1", "r2")), dict(target=("c2", "r1"))):
                other = second(**collision)
                if winner is WS:
                    self.assertTrue(matches_release_history(OWNER, *other, winner=WS))
                self.assertFalse(accepted(other=other))
            for used in (pending.transaction, pending.nonce_commit, read.nonce_commit):
                for key in ("tx", "commit", "probe_tx"):
                    other = second(**{key: used})
                    if winner is WS:
                        self.assertTrue(matches_release_history(OWNER, *other, winner=WS))
                    self.assertFalse(accepted(other=other))
            self.assertFalse(accepted(other=first))
            self.assertFalse(accepted(left=right, other=right))

    def test_closed_response_requires_complete_zero_send_evidence(self):
        from runtime_activation_recovery import Closure, matches_closed_response

        target = ("connection", "response")
        for reason in ("unknown", "revoked", "disconnected", "response_lost"):
            trace = ("commit_sent", "ack_lost", "lookup", reason, "closed")
            record = None if reason == "unknown" else READ.record
            closed = Closure(PENDING.request, PENDING.transaction, target, "probe", "probe_tx",
                             130, trace, record, (), (), 0, 0)

            def accepted(observed=closed, cause=reason, pending=PENDING):
                return matches_closed_response(OWNER, pending, target, cause, observed)

            self.assertTrue(accepted())
            self.assertFalse(accepted(None))
            self.assertFalse(accepted(cause="rollback"))
            self.assertFalse(accepted(cause="revoked" if reason == "unknown" else "unknown"))
            self.assertFalse(accepted(pending=HTTP))
            self.assertFalse(accepted(pending=WS))
            self.assertFalse(accepted(pending=LATER))
            self.assertFalse(accepted(pending=replace(PENDING, writes=PENDING.writes[:-1])))
            for field in fields(closed):
                self.assertFalse(accepted(replace(closed, **{field.name: False})))
            for i in range(len(trace)):
                self.assertFalse(accepted(replace(closed, trace=trace[:i] + trace[i+1:])))
            for step in ("reopen", "release", "rollback", "commit_sent", "notify", "closed"):
                self.assertFalse(accepted(replace(closed, trace=trace + (step,))))
            for bad in (trace[::-1], list(trace), trace[:3] + ("committed", "closed"),
                        trace[:3] + ("rollback", "closed"), trace[:-1] + (None,)):
                self.assertFalse(accepted(replace(closed, trace=bad)))
            mutations = {
                "request": ("other",), "transaction": ("other_tx",),
                "target": (("other", "response"), ("connection", "other"), list(target)),
                "nonce": (" ", PENDING.nonce),
                "nonce_commit": ("", PENDING.nonce_commit, PENDING.transaction),
                "checked_at": (119, 160, 130.0), "sends": ((target,), (("other", "response"),), []),
                "business_writes": (PENDING.writes, []), "retries": (1,), "early_notifications": (1,),
                "committed_record": (READ.record if record is None else None, PENDING, HTTP,
                                     replace(PENDING, result_time=120.0),
                                     replace(PENDING, writes=PENDING.writes[:-1]),
                                     replace(PENDING, transaction="other_tx")),
            }
            for name, values in mutations.items():
                for value in values:
                    with self.subTest(reason=reason, field=name):
                        self.assertFalse(accepted(replace(closed, **{name: value})))

    def test_timely_lookup_expires_before_send_preserving_committed_history(self):
        from runtime_activation_recovery import ExpiryClosure, matches_expiry_closure

        original = ("connection", "response")
        # Independent preparation chose an earlier deadline than the maximum.
        deadline = 150
        pending = replace(PENDING, proof_exp=deadline)
        read = replace(READ, record=replace(pending), checked_at=149, releases=0)
        trace = ("verified", "expired", "discarded", "closed", "history_read")
        history = (("tx1", "running", "sandbox"), ("tx1", "active", "session"),
                   ("tx1", "sandbox.running", "sandbox"), ("tx1", "session.activated", "range"))
        closed = ExpiryClosure("h1", original, 150, trace, (), 0, (), 151, OWNER, history)

        def valid(observed=closed, claim=pending, lookup=read, expiry=deadline):
            return matches_expiry_closure(OWNER, claim, original, expiry, lookup, observed)

        self.assertTrue(valid())
        self.assertTrue(valid(replace(closed, decision_at=151)))
        self.assertTrue(valid(replace(closed, history=history[2:] + history[:2])))
        self.assertFalse(valid(replace(closed, decision_at=149)))
        for stamp in (150, 151):
            self.assertFalse(valid(lookup=replace(read, checked_at=stamp)))
        self.assertFalse(valid(expiry=150.0))
        self.assertFalse(valid(lookup=replace(read, releases=1)))
        self.assertFalse(valid(lookup=replace(read, record=pending)))
        for shifted in (149, 151, 160):
            changed = replace(pending, proof_exp=shifted)
            later = replace(closed, decision_at=161, history_at=162)
            self.assertFalse(valid(later, changed, replace(read, record=replace(changed), checked_at=148)))
        for field in fields(closed):
            self.assertFalse(valid(replace(closed, **{field.name: False})))
        for key, bad in dict(request="foreign", target=("other", "response"), history_at=149,
                             history_binding=OWNER[:2] + ("old",) + OWNER[3:], retries=1,
                             sends=(original,), business_writes=history).items():
            self.assertFalse(valid(replace(closed, **{key: bad})))
        for i in range(len(trace)):
            self.assertFalse(valid(replace(closed, trace=trace[:i] + trace[i+1:])))
        for step in ("release", "lookup", "rollback", "reopen"):
            self.assertFalse(valid(replace(closed, trace=trace + (step,))))
        for i, (_, kind, subject) in enumerate(history):
            for patch in ((), (history[i], history[i]), (("other", kind, subject),),
                          (("tx1", kind, "wrong"),), (("tx1", kind, 1),), (history[i-1],)):
                self.assertFalse(valid(replace(closed, history=history[:i] + patch + history[i+1:])))
        self.assertFalse(valid(replace(closed, history=history[:2] + history[2:][::-1])))

    def test_success_respects_independent_preparation_and_current_deadlines(self):
        from runtime_activation_recovery import Preparation, matches_prepared_release

        original = Preparation("h1", OWNER, 100, 180, 200, 170, 135)
        pending = replace(PENDING, proof_exp=135)
        read = replace(READ, record=replace(pending), checked_at=134)

        def valid(preparation=original, lookup=read, lease=250, grace=220):
            return matches_prepared_release(preparation, pending, lookup, lease, grace)

        self.assertTrue(valid())
        self.assertTrue(valid(lease=135, grace=135))
        for at in (135, 136):
            self.assertFalse(valid(lookup=replace(read, checked_at=at)))
        for limit in (133, 134, 200.0, True, None):
            self.assertFalse(valid(lease=limit))
            self.assertFalse(valid(grace=limit))
        for bad in (None, replace(original, request="other"), replace(original, proof_exp=135.0),
                    replace(original, binding=OWNER[:2] + ("old",) + OWNER[3:])):
            self.assertFalse(valid(preparation=bad))
        for field in fields(original):
            self.assertFalse(valid(preparation=replace(original, **{field.name: False})))

        # Two agreeing projections can both drift away from the original preparation.
        for key, value in dict(prepared_at=101, credential_exp=181, lease_end=250,
                               grace_end=220, proof_exp=160).items():
            changed = replace(pending, **{key: value})
            observed = replace(read, record=replace(changed))
            self.assertTrue(matches_recovered_release(OWNER, changed, observed))
            self.assertFalse(matches_prepared_release(original, changed, observed, 250, 220))
        late = replace(READ, checked_at=140)
        self.assertTrue(matches_recovered_release(OWNER, PENDING, late))
        self.assertFalse(matches_prepared_release(original, PENDING, late, 250, 220))
        self.assertFalse(valid(lookup=replace(read, authorized=False)))

    def test_each_lookup_requires_its_own_current_deadlines(self):
        from runtime_activation_recovery import Preparation, matches_prepared_history, matches_release_history

        original = Preparation("h1", OWNER, 100, 180, 200, 170, 135)
        target = ("connection", "response")
        plan = (("probe", "probe_tx", target), ("fresh", "read_nonce", target))
        limits = (("probe", "probe_tx", 130, 131, 131), ("fresh", "read_nonce", 134, 250, 220))
        pending = replace(PENDING, proof_exp=135)
        read = replace(READ, record=replace(pending), checked_at=134)
        probe = replace(read, nonce="probe", nonce_commit="probe_tx", checked_at=130, releases=0)
        rows = ((probe, target, ()), (read, target, (target,)))

        def accepted(deadlines=limits, prepared=original, history=rows):
            return matches_prepared_history(prepared, pending, target, plan, history, deadlines)

        self.assertTrue(accepted())
        self.assertFalse(accepted(prepared=replace(original, proof_exp=135.0)))
        self.assertFalse(accepted(history=rows[::-1]))
        for bad in (None, list(limits), limits[:1], limits[::-1], limits + limits[:1]):
            self.assertFalse(accepted(bad))
        for i, row in enumerate(limits):
            for bad in (None, list(row), row[:-1], ("wrong",) + row[1:], (row[0], "wrong") + row[2:],
                        row[:2] + (row[2] + 1,) + row[3:], row[:2] + (float(row[2]),) + row[3:]):
                self.assertFalse(accepted(limits[:i] + (bad,) + limits[i+1:]))
            for j in (3, 4):
                for cutoff in (row[2] - 1, row[2], float(row[j]), True):
                    bad = row[:j] + (cutoff,) + row[j+1:]
                    self.assertFalse(accepted(limits[:i] + (bad,) + limits[i+1:]))

        late = replace(READ, checked_at=140)
        drift = ((replace(probe, record=READ.record), target, ()), (late, target, (target,)))
        later = (limits[0], ("fresh", "read_nonce", 140, 250, 220))
        self.assertTrue(matches_release_history(OWNER, PENDING, target, plan, drift))
        self.assertFalse(matches_prepared_history(original, PENDING, target, plan, drift, later))
