"""§3.10.4 synthetic history, times in microseconds. No clocks or runtime calls."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager.cleanup import (
        CleanupRound, CleanupTiming, ExpectedRound, RoundEvidence, TimingStatus, check_cleanup_timing,
    )
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ID = "0" * 26
ROOT = UUID(int=1)
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, UUID(int=2))
TIMES = ((0, 10, 1000010), (1000010, 1000020, 4000020),
         (4000020, 4000030, 13000030), (13000030, 13000040, None))


def history(binding=B):
    expected, evidence = [], []
    for i, (start, failure, due) in enumerate(TIMES):
        intent = UUID(int=10+i)
        record = CleanupRound(binding, ROOT, intent, i, start, failure)
        first = ClaimRecord(binding, intent, "synthetic-private", i, 1, start, start+1, UUID(int=30))
        second = replace(first, step="endpoint")
        ended = ClaimEvidence(first, "stopped", start+2, ROOT, "ended", failure, ROOT)
        other = replace(ended, record=second, external_result="not_executed")
        expected.append(ExpectedRound(record, (first, second)))
        evidence.append(RoundEvidence(replace(record), (other, ended), due))
    return tuple(expected), tuple(evidence)


X, Y = history()
PENDING = CleanupTiming(TimingStatus.PENDING, None)


class TimingTests(unittest.TestCase):
    def pending(self, expected=X, evidence=Y, at=10**12, binding=B, parent=ROOT):
        self.assertEqual(check_cleanup_timing(binding, parent, expected, evidence, at), PENDING)

    def test_restarts_use_original_failure_and_shared_budget(self):
        for binding in (B, replace(B, sandbox_kind="code_exec")):
            records, proofs = history(binding)
            for n, (_, failure, due) in enumerate(TIMES[:3], 1):
                def check(now):
                    return check_cleanup_timing(binding, ROOT, records[:n][::-1], proofs[:n], now)
                for now in (failure, failure+7, due-1, due-1):
                    self.assertEqual(check(now), CleanupTiming(TimingStatus.WAITING, due-now))
                for now in (due, due+1, 10**12):
                    self.assertEqual(check(now), CleanupTiming(TimingStatus.DUE, 0))
                self.assertEqual(check(failure-1), PENDING)
            for now in (13000040, 10**12):
                result = check_cleanup_timing(binding, ROOT, records, proofs[::-1], now)
                self.assertEqual(result, CleanupTiming(TimingStatus.EXHAUSTED, None))

    def test_pending_tail_never_exhausts_or_reopens(self):
        record = replace(X[-1].record, failure_confirmed_at=None)
        for claims in ((), X[-1].claims):
            tail = replace(X[-1], record=record, claims=claims)
            self.pending(X[:-1]+(tail,), Y[:-1]+(replace(Y[-1], record=record),))
        self.pending(X[:-1], Y)
        self.pending(X, Y[:-1])
        self.pending(evidence=Y[:-1]+(replace(Y[-1], next_attempt_at=10**11),))

    def test_exact_inventory(self):
        for indexes in ((), (1,), (0, 2), (0, 1, 1), (0, 1, 2, 3, 3)):
            self.pending(tuple(X[i] for i in indexes), tuple(Y[i] for i in indexes))
        self.pending(X[:-1]+(X[2],))
        self.pending(evidence=Y[:-1]+(Y[2],))
        self.pending(parent=UUID(int=50))
        self.pending(binding=replace(B, scenario_version=True))
        self.pending(at=10**12+0.0)
        self.pending(list(X))
        self.pending(evidence=list(Y))

    def test_records_checked_on_both_sides(self):
        for changes in (dict(binding=replace(B, generation=ROOT)), dict(binding=replace(B, scenario_version=True)),
                        dict(binding=replace(B, session_id="ses_"+"1"*26)), dict(parent_intent_id=UUID(int=9)),
                        dict(intent_id=ROOT), dict(intent_id=X[1].record.intent_id), dict(registered_at=False),
                        dict(attempt_no=False), dict(failure_confirmed_at=10.0), dict(failure_confirmed_at=None),
                        dict(registered_at=-1), dict(registered_at=11), dict(attempt_no=4)):
            bad = replace(X[0].record, **changes)
            left = (replace(X[0], record=bad),) + X[1:]
            right = (replace(Y[0], record=bad),) + Y[1:]
            self.pending(left)
            self.pending(evidence=right)
            self.pending(left, right)

    def test_registration_may_not_anticipate_backoff(self):
        for n, (start, _, due) in enumerate(TIMES):
            if n:
                early = replace(X[n].record, registered_at=start-1)
                self.pending(X[:n]+(replace(X[n], record=early),), Y[:n]+(replace(Y[n], record=early),))
            if due is not None:
                for wrong in (None, due-1, due+1, float(due)):
                    self.pending(X[:n+1], Y[:n]+(replace(Y[n], next_attempt_at=wrong),))

    def test_complete_claims_required_at_failure(self):
        early, proof = Y[0].claims
        for changes in (dict(revocation_verified_at=None), dict(external_result=None),
                        dict(external_verified_at=11), dict(revocation_basis="restart"),
                        dict(external_result="not_executed"), dict(external_verifier=proof.record.executor)):
            self.pending(evidence=(replace(Y[0], claims=(early, replace(proof, **changes))),)+Y[1:])
        self.pending((replace(X[0], claims=X[0].claims[:1]),)+X[1:])
        self.pending(evidence=(replace(Y[0], claims=(proof,)),)+Y[1:])
        self.pending(evidence=(replace(Y[0], claims=True),)+Y[1:])

    def test_complete_but_wrong_round_or_intent(self):
        for changes in (dict(attempt_no=0), dict(intent_id=UUID(int=99)), dict(claimed_at=1000009)):
            proof = Y[1].claims[1]
            record = replace(proof.record, **changes)
            left = replace(X[1], claims=(record,))
            right = replace(Y[1], claims=(replace(proof, record=record),))
            self.pending((X[0], left), (Y[0], right))

    def test_coincident_zero_times_and_boolean_impostors(self):
        record = replace(X[0].record, failure_confirmed_at=0)
        claim = replace(X[0].claims[0], revoked_at=0)
        proof = replace(Y[0].claims[1], record=claim, revocation_verified_at=0, external_verified_at=0)
        left = ExpectedRound(record, (claim,))
        right = RoundEvidence(record, (proof,), 1_000_000)
        result = check_cleanup_timing(B, ROOT, (left,), (right,), 0)
        self.assertEqual(result, CleanupTiming(TimingStatus.WAITING, 1_000_000))
        self.pending((left,), (right,), at=False)
        bad = replace(record, failure_confirmed_at=False)
        self.pending((replace(left, record=bad),), (right,))
        self.pending((left,), (replace(right, record=bad),))

    def test_no_leaks_or_mutation(self):
        saved = deepcopy((X, Y))
        out = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stderr(out), redirect_stdout(out):
            result = check_cleanup_timing(B, ROOT, X, Y, 10**12)
            self.pending((object.__new__(ExpectedRound),), Y[:1])
        self.assertEqual(out.getvalue(), "")
        self.assertEqual((X, Y), saved)
        self.assertEqual([f.name for f in fields(result)], ["status", "remaining_us"])
        self.assertEqual({v.value for v in TimingStatus}, {"waiting", "due", "exhausted", "pending"})
        for obj in (X[0], X[0].record, Y[0], result):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(ID, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, fields(obj)[0].name, None)
