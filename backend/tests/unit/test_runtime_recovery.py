"""§3.10.3: independent synthetic inventories, no runtime calls."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager.recovery import ClaimCheck, ClaimEvidence, ClaimRecord, verify_claims
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, INTENT, EXEC, REVIEW, OTHER = (UUID(int=n) for n in range(6))
ID = "0" * 26
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)
R = ClaimRecord(B, INTENT, "synthetic-private", 1, 1, 0, 1, EXEC)
E = ClaimEvidence(R, "stopped", 2, REVIEW, "not_executed", 3, REVIEW)
NEXT = replace(R, epoch=2**63 - 1, claimed_at=3, revoked_at=3)
LAST = ClaimEvidence(NEXT, "fenced", 3, OTHER, "ended", 3, REVIEW)


class Derived(str):
    pass


class ClaimTests(unittest.TestCase):
    def pending(self, expected=(R,), evidence=(E,), binding=B, as_of=3):
        self.assertIs(verify_claims(binding, expected, evidence, as_of), ClaimCheck.PENDING)

    def test_independent_groups_and_unordered_skipped_epochs(self):
        for kind in ("range", "code_exec"):
            binding = replace(B, sandbox_kind=kind)
            first, last = (replace(r, binding=binding) for r in (R, NEXT))
            other_step = replace(first, step="endpoint")
            other_round = replace(first, intent_id=OTHER, attempt_no=3)
            expected = (last, other_round, first, other_step)
            proof = (replace(E, record=other_step, external_result="ended"),
                     replace(E, record=first), replace(LAST, record=last), replace(E, record=other_round))
            before = deepcopy((expected, proof))
            self.assertIs(verify_claims(binding, expected, proof, 3), ClaimCheck.COMPLETE)
            self.assertEqual((expected, proof), before)

    def test_initial_round_zero_is_not_false(self):
        initial = replace(R, attempt_no=0)
        proof = replace(E, record=initial)
        self.assertIs(verify_claims(B, (initial,), (proof,), 3), ClaimCheck.COMPLETE)
        disguised = replace(initial, attempt_no=False)
        self.assertEqual(initial, disguised)
        self.pending((disguised,), (proof,))
        self.pending((initial,), (replace(proof, record=disguised),))

    def test_inventory_must_match_exactly(self):
        self.pending((), ())
        self.pending((R, NEXT), (LAST,))
        self.pending((R, NEXT), (E, replace(LAST, record=replace(NEXT, step="another"))))
        self.pending((NEXT,), (E, LAST))
        self.pending((R, R), (E, LAST))
        self.pending((R, NEXT), (LAST, LAST))
        self.pending((R, R), (E, E))
        self.pending((NEXT,), (E,))
        self.pending((R,), (replace(E, record=replace(R, executor=OTHER)),))
        self.pending((R,), (replace(E, record=replace(R, claimed_at=1)),))
        self.pending((R,), (replace(E, record=replace(R, intent_id=OTHER)),))
        wrong_round = replace(NEXT, step="network", attempt_no=2)
        self.pending((R, wrong_round), (E, replace(LAST, record=wrong_round)))

    def test_generation_and_owner(self):
        for wrong in (replace(B, generation=OTHER), replace(B, sandbox_kind="code_exec"),
                      replace(B, session_id="ses_" + "1"*26), replace(B, student_id="usr_" + "1"*26)):
            record = replace(R, binding=wrong)
            self.pending((record,), (replace(E, record=record),))
            self.pending(binding=wrong)

    def test_reclaim_requires_prior_nonexecution_and_verification(self):
        for changes in (dict(external_result="ended"), dict(external_result=None),
                        dict(external_verified_at=4), dict(revocation_basis=None)):
            self.pending((R, NEXT), (LAST, replace(E, **changes)), as_of=4)
        early = replace(NEXT, claimed_at=2)
        self.pending((R, early), (replace(LAST, record=early), E))

    def test_revocation_and_external_finality(self):
        for basis in ("timeout", "restart", "lock_released", "db_revoked", "STOPPED", "fenced ",
                      None, Derived("stopped")):
            self.pending(evidence=(replace(E, revocation_basis=basis),))
        for outcome in (None, "unknown", "pending", "absent", Derived("ended")):
            self.pending(evidence=(replace(E, external_result=outcome),))
        for key in ("revocation_verifier", "external_verifier"):
            for verifier in (EXEC, ZERO, None, str(REVIEW)):
                self.pending(evidence=(replace(E, **{key: verifier}),))

    def test_time_order_and_exact_types(self):
        same = replace(R, claimed_at=1)
        proof = replace(E, record=same, revocation_verified_at=1, external_verified_at=1)
        self.assertIs(verify_claims(B, (same,), (proof,), 1), ClaimCheck.COMPLETE)
        for value in (-1, True, 1.0, None, 0):
            self.pending((same,), (proof,), as_of=value)
        self.pending(as_of=2)
        for changes in (dict(revocation_verified_at=0), dict(external_verified_at=1),
                        dict(external_verified_at=None), dict(revocation_verified_at=None)):
            self.pending(evidence=(replace(E, **changes),))
        for field in ("external_verified_at", "revocation_verified_at"):
            self.pending((same,), (replace(proof, **{field: True}),))

    def test_reject_invalid_even_when_both_sides_agree(self):
        for changes in (dict(attempt_no=-1), dict(attempt_no=4), dict(epoch=0), dict(epoch=2**63),
                        dict(intent_id=ZERO), dict(executor=ZERO), dict(step=""), dict(step="a b"),
                        dict(step="x\0"), dict(revoked_at=None), dict(claimed_at=-1), dict(claimed_at=2)):
            bad = replace(R, **changes)
            self.pending((bad,), (replace(E, record=bad),))
        for bad in (replace(B, generation=ZERO), replace(B, scenario_version=True)):
            record = replace(R, binding=bad)
            self.pending((record,), (replace(E, record=record),), binding=bad)

    def test_equal_but_not_exact_on_either_side(self):
        for bad in (replace(R, epoch=True), replace(R, attempt_no=True), replace(R, claimed_at=False),
                    replace(R, revoked_at=True), replace(R, step=Derived(R.step)),
                    replace(R, binding=replace(B, scenario_version=True))):
            self.assertEqual(bad, R)
            self.pending((bad,))
            self.pending(evidence=(replace(E, record=bad),))
        self.pending(binding=replace(B, scenario_version=True))
        self.pending([R])
        self.pending(type("DerivedTuple", (tuple,), {})((R,)))
        self.pending(evidence=type("DerivedTuple", (tuple,), {})((E,)))
        self.pending(evidence=(replace(E, record=None),))
        self.pending(evidence=[E])
        self.pending((None,))
        self.pending(evidence=(None,))

    def test_private_immutable_inputs_and_only_enum_outputs(self):
        for obj, field in ((R, "step"), (E, "record")):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(R.step, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        self.assertEqual({m.value for m in ClaimCheck}, {"complete", "pending"})
        out = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(out), redirect_stderr(out):
            self.assertIs(verify_claims(B, (R,), (E,), 3), ClaimCheck.COMPLETE)
            self.pending(evidence=(replace(E, external_result=R.step),))
            self.pending((object.__new__(ClaimRecord),))
        self.assertEqual(out.getvalue(), "")
