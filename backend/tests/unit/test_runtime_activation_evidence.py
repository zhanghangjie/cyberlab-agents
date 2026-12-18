"""Independent synthetic records for R-064. No service calls, credentials or migrations."""

import unittest
from dataclasses import fields, replace

from runtime_activation_evidence import Access, matches_activation
from runtime_cutover_evidence import Cutover, matches_cutover


OWNER = ("session", "sandbox", "generation", "student", "acct2", "member3")
HTTP = Access(
    "range", "h1", OWNER, OWNER, OWNER, OWNER, "range_proxy", "isolated_sm_validator",
    "n1", 100, 110, 110, "nonce1", "", "", 180, 200, 170, 160, "complete_2xx",
    ("tx1", "h1", OWNER, "ref1", "range"), "ref1", 115, 120, "tx1", "first",
    (("tx1", "consume", "ref1"), ("tx1", "running", "sandbox"), ("tx1", "active", "session"),
     ("tx1", "sandbox.running", "sandbox"), ("tx1", "session.activated", "range"),
     ("tx1", "result", "h1")), "confirmed_once",
)
WS = Access(
    "terminal", "w2", OWNER, OWNER, OWNER, OWNER, "range_proxy", "isolated_sm_validator",
    "n2", 105, 109, 111, "nonce2", "ticket_tx2", "ticket2", 155, 200, 170, 155,
    "same_attach_connected", ("tx2", "w2", OWNER, "ref2", "terminal"), "ref2",
    115, 118, "tx2", "first",
    (("tx2", "consume", "ref2"), ("tx2", "running", "sandbox"), ("tx2", "active", "session"),
     ("tx2", "sandbox.running", "sandbox"), ("tx2", "session.activated", "terminal"),
     ("tx2", "result", "w2")), "confirmed_once",
)


class ActivationTests(unittest.TestCase):
    def test_either_winner_only_one_event_pair(self):
        for winner, other in ((HTTP, WS), (WS, HTTP)):
            self.assertTrue(matches_activation(OWNER, (winner,)))
            later = replace(other, lock_time=125, result_time=126, outcome="already_active",
                            writes=other.writes[:1] + other.writes[-1:])
            self.assertTrue(matches_activation(OWNER, (winner, later)))
            self.assertFalse(matches_activation(OWNER, (winner, other)))
            self.assertFalse(matches_activation(OWNER, (winner, replace(later, lock_time=114))))
            self.assertFalse(matches_activation(OWNER, (winner, replace(later, writes=other.writes))))
            self.assertFalse(matches_activation(OWNER, (winner, replace(later, nonce=winner.nonce))))

    def test_trust_and_deadlines(self):
        for stamp in (80, 140):
            self.assertTrue(matches_activation(OWNER, (replace(HTTP, signed_at=stamp),)))
        for key, value in dict(context="ordinary_sql", caller="browser", upstream="cached",
                               reference="ref2", proof=WS.proof, signed_at=79, lease_end=159,
                               grace_end=119, proof_exp=161, credential_exp=119,
                               nonce_commit="tx1", delivery="unknown").items():
            self.assertFalse(matches_activation(OWNER, (replace(HTTP, **{key: value}),)))
        for a in (WS, HTTP):
            expired = replace(a, lock_time=a.proof_exp, result_time=a.proof_exp)
            self.assertFalse(matches_activation(OWNER, (expired,)))
            for field in fields(a):
                bad = replace(a, **{field.name: True})
                self.assertFalse(matches_activation(OWNER, (bad,)))
            for i in range(len(a.proof)):
                bad = replace(a, proof=a.proof[:i] + ("unrelated",) + a.proof[i+1:])
                self.assertFalse(matches_activation(OWNER, (bad,)))
        self.assertFalse(matches_activation(OWNER, (replace(WS, upstream="ticket_only"),)))

    def test_revoked_even_after_rejoin_and_old_bindings(self):
        for i in range(len(OWNER)):
            old = OWNER[:i] + ("old",) + OWNER[i+1:]
            for stage in ("issued", "prepared", "locked", "released"):
                self.assertFalse(matches_activation(OWNER, (replace(HTTP, **{stage: old}),)))
            self.assertFalse(matches_activation(old, (WS,)))

    def test_rollback_does_not_free_ticket_or_nonce(self):
        failed = replace(WS, outcome="second_event_failed", writes=(), delivery="withheld")
        self.assertTrue(matches_activation(OWNER, (failed, HTTP)))
        for key, value in dict(writes=WS.writes[:-2], delivery="confirmed_once",
                               ticket_commit="", nonce_commit="", ticket="",
                               nonce="").items():
            self.assertFalse(matches_activation(OWNER, (replace(failed, **{key: value}),)))
        self.assertFalse(matches_activation(OWNER, (replace(failed, ticket_commit="tx2"),)))
        self.assertFalse(matches_activation(OWNER, (replace(failed, ticket_commit="nonce2"),)))
        other = replace(failed, request="w3", nonce="n3", transaction="tx3", reference="ref3",
                        proof=("tx3", "w3", OWNER, "ref3", "terminal"), nonce_commit="nonce3",
                        ticket_commit="ticket_tx3", ticket="ticket3")
        self.assertTrue(matches_activation(OWNER, (failed, other)))
        for key in ("ticket", "nonce", "ticket_commit", "nonce_commit"):
            replay = replace(other, **{key: getattr(failed, key)})
            self.assertFalse(matches_activation(OWNER, (failed, replay)))

        same_reference = replace(other, reference="ref2",
                                 proof=("tx3", "w3", OWNER, "ref2", "terminal"))
        same_request = replace(other, request="w2",
                               proof=("tx3", "w2", OWNER, "ref3", "terminal"))
        self.assertFalse(matches_activation(OWNER, (failed, same_reference)))
        self.assertFalse(matches_activation(OWNER, (failed, same_request)))

    def test_atomic_and_ordered_writes(self):
        writes = HTTP.writes
        for i, (_, name, subject) in enumerate(writes):
            for part in ((), (("other", name, subject),), (writes[i], writes[i])):
                bad = replace(HTTP, writes=writes[:i] + part + writes[i+1:])
                self.assertFalse(matches_activation(OWNER, (bad,)))
        swapped = writes[:3] + (writes[4], writes[3], writes[5])
        self.assertFalse(matches_activation(OWNER, (replace(HTTP, writes=swapped),)))


START = (("close", 1), ("drain", 2), ("fence_and_verify", 3), ("baseline", 4),
         ("approved_expand", 5), ("disable_old_writes", 6), ("backfill", 7))
OPEN = Cutover(
    "open", START + (("rotate", 8), ("invalidate_old", 9), ("reject_old", 10),
                     ("verified_links_and_quota", 80), ("constraints", 81), ("grant_commit", 82),
                     ("evidence_events_revokers", 83), ("recovery_proxy", 84),
                     ("approved_run", 85), ("open", 86)),
    (("legacy_a", "g1", "legacy_a"), ("legacy_b", "g2", "legacy_b")),
    (("create", 4), ("owner", 4), ("revoke_public", 4), ("revoke_others", 4),
     ("minimal", 4), ("validator_only", 4)),
    "disabled", ("legacy_c", "isolated", "charged"), ("event", "loss", "history", "slot"),
    70, 0, 71,
)
CLOSED = replace(OPEN, outcome="interrupted_closed", timeline=START + (("interrupt", 8),),
                 grants=(), mappings=OPEN.mappings[:1])
BACK = replace(OPEN, outcome="rollback_closed", rollback_window_end=160, replay_preserved_until=161,
               timeline=OPEN.timeline + (("close_and_stop_claims", 90), ("revoke_execute", 91),
                                         ("drain_reconcile", 92), ("invalidate", 93),
                                         ("incompatible_closed", 94)))


class CutoverTests(unittest.TestCase):
    def test_preconditions_and_old_writer(self):
        for sample in (CLOSED, OPEN, BACK):
            self.assertTrue(matches_cutover(sample))
            self.assertFalse(matches_cutover(replace(sample, old_writer="resumed")))
            for field in fields(sample):
                self.assertFalse(matches_cutover(replace(sample, **{field.name: False})))
            steps = sample.timeline
            for i in range(len(steps)):
                missing = steps[:i] + steps[i+1:]
                self.assertFalse(matches_cutover(replace(sample, timeline=missing)))
                duplicate = steps[:i+1] + steps[i:]
                self.assertFalse(matches_cutover(replace(sample, timeline=duplicate)))
            for i in range(len(steps)-1):
                reverse = steps[:i] + (steps[i+1], steps[i]) + steps[i+2:]
                self.assertFalse(matches_cutover(replace(sample, timeline=reverse)))

    def test_partial_migration_quarantine_and_grants(self):
        self.assertFalse(matches_cutover(replace(CLOSED, outcome="open")))
        self.assertFalse(matches_cutover(replace(CLOSED, grants=OPEN.grants)))
        self.assertFalse(matches_cutover(replace(OPEN, mappings=CLOSED.mappings)))
        for wrong in (("legacy_b", "g1", "legacy_b"), ("legacy_b", "g2", "legacy_a"),
                      ("legacy_c", "g2", "legacy_c"), ("legacy_a", "g2", "legacy_a")):
            self.assertFalse(matches_cutover(replace(OPEN, mappings=OPEN.mappings[:1] + (wrong,))))
        self.assertFalse(matches_cutover(replace(OPEN, quarantined=("legacy_c", "isolated", "free"))))
        for i, (duty, _) in enumerate(OPEN.grants):
            for row in ((), ((duty, 5),), (("public", 4),)):
                grants = OPEN.grants[:i] + row + OPEN.grants[i+1:]
                self.assertFalse(matches_cutover(replace(OPEN, grants=grants)))

    def test_activation_execute_is_exclusive_to_isolated_validator(self):
        # R-066 §3.10.1: an SM module label alone cannot establish the login identity.
        for sample in (OPEN, BACK):
            base = tuple(row for row in sample.grants if row[0] != "validator_only")
            for extra in ((), (("sm_only", 4),), (("ordinary_sm", 4),),
                          (("validator_only", 4), ("sm_only", 4)), (("validator_only", 5),)):
                with self.subTest(outcome=sample.outcome, extra=extra):
                    self.assertFalse(matches_cutover(replace(sample, grants=base + extra)))
            with self.subTest(outcome=sample.outcome, valid=True):
                self.assertTrue(matches_cutover(sample))

    def test_replay_window_precedes_verification(self):
        for sample in (OPEN, BACK):
            for checkpoint, allowed, rejected in (
                ("reject_old", 69, (70, 72)), ("verified_links_and_quota", 71, (70, 69)),
            ):
                for at in (allowed, *rejected):
                    steps = tuple((k, at if k == checkpoint else t) for k, t in sample.timeline)
                    self.assertEqual(matches_cutover(replace(sample, timeline=steps)), at == allowed)

    def test_rollback_preserves_history_and_replay_window(self):
        for i in range(len(BACK.retained)):
            history = BACK.retained[:i] + BACK.retained[i+1:]
            self.assertFalse(matches_cutover(replace(BACK, retained=history)))
        self.assertFalse(matches_cutover(replace(OPEN, window_end=81, replay_preserved_until=82)))
        self.assertFalse(matches_cutover(replace(BACK, replay_preserved_until=160)))
        self.assertFalse(matches_cutover(replace(BACK, outcome="open")))
        self.assertFalse(matches_cutover(replace(BACK, timeline=BACK.timeline + (("open", 162),))))

    def test_interrupted_cutover_requires_independent_committed_history(self):
        from runtime_cutover_evidence import matches_cutover_recovery

        observed = replace(CLOSED)
        readback = ("independent_committed", 8, observed)
        checkpoints = CLOSED.timeline[5:] + (("readback", 8),) + BACK.timeline[7:]
        checks = tuple((name, at, "disabled") for name, at in checkpoints)

        def accepted(read=readback, opened=OPEN, back=BACK, writers=checks):
            return matches_cutover_recovery(CLOSED, read, opened, back, writers)

        self.assertTrue(accepted())
        for bad in (None, list(readback), readback[:2], ("unknown", 8, observed),
                    ("uncommitted", 8, observed), (readback[0], 8, CLOSED),
                    (readback[0], 8, replace(observed, mappings=OPEN.mappings[1:])),
                    (readback[0], 8, replace(observed, quarantined=("legacy_c", "isolated", "free")))):
            self.assertFalse(accepted(read=bad))
        for at in (7, 9, 8.0, True):
            self.assertFalse(accepted(read=(readback[0], at, observed)))

        fork = (("legacy_a", "g3", "legacy_a"), OPEN.mappings[1])
        self.assertTrue(matches_cutover(replace(OPEN, mappings=fork)))
        self.assertFalse(accepted(opened=replace(OPEN, mappings=fork), back=replace(BACK, mappings=fork)))
        self.assertFalse(accepted(back=replace(BACK, mappings=fork)))
        self.assertFalse(accepted(opened=replace(OPEN, replay_preserved_until=162)))
        self.assertFalse(accepted(back=replace(BACK, window_end=69)))
        self.assertFalse(accepted(back=replace(BACK, grants=tuple((op, 5) for op, _ in BACK.grants))))
        self.assertFalse(accepted(back=replace(BACK, timeline=(("close", 2),) + BACK.timeline[1:])))

        for bad in (None, list(checks), checks[::-1], checks + checks[:1]):
            self.assertFalse(accepted(writers=bad))
        for i, (name, at, state) in enumerate(checks):
            self.assertFalse(accepted(writers=checks[:i] + checks[i+1:]))
            for bad in ((name, at, "resumed"), (name, at, "unknown"), (name, at + 1, state),
                        (name, float(at), state), (name, at), None, list(checks[i])):
                self.assertFalse(accepted(writers=checks[:i] + (bad,) + checks[i+1:]))
