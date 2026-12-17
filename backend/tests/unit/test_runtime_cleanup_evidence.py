"""§3.10.5: independent resource inventories, no runtime or storage."""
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
    from cyberlab.sandbox_manager.cleanup_evidence import (
        ResourceCheck, ResourceEvidence, ResourceTarget, verify_cleanup_evidence,
    )
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, ROOT, OLD, NEW, OTHER, REVIEW, CREATE, CHILD = (UUID(int=i) for i in range(9))
ID = "0" * 26
MARKER = "synthetic-private"
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)


def snapshot(binding=B):
    first = ClaimRecord(binding, CREATE, "container", 0, 1, 0, 1, OLD)
    last = ClaimRecord(binding, CREATE, "container", 0, 2, 3, 4, NEW)
    cleanup = ClaimRecord(binding, CHILD, "container", 1, 1, 7, 8, OTHER)
    proofs = (ClaimEvidence(cleanup, "fenced", 9, REVIEW, "ended", 10, REVIEW),
              ClaimEvidence(first, "stopped", 2, REVIEW, "not_executed", 3, REVIEW),
              ClaimEvidence(last, "stopped", 5, REVIEW, "ended", 6, REVIEW))
    network = binding.sandbox_kind == "range"
    expected = (ResourceTarget(binding, ROOT, "container", True, MARKER),
                ResourceTarget(binding, ROOT, "endpoint", False, None),
                ResourceTarget(binding, ROOT, "network", network, "net" if network else None))
    evidence = (ResourceEvidence(ResourceTarget(binding, ROOT, "container", True, MARKER), "released", 11, REVIEW),
                ResourceEvidence(ResourceTarget(binding, ROOT, "endpoint", False, None), "not_applicable", 10, REVIEW),
                ResourceEvidence(ResourceTarget(binding, ROOT, "network", network, "net" if network else None),
                                 "released" if network else "not_applicable", 12, REVIEW))
    return dict(binding=binding, parent_intent_id=ROOT, expected=expected, evidence=evidence,
                claims=(last, cleanup, first), claim_evidence=proofs, as_of=12)


class Derived(str):
    pass


class ResourceTests(unittest.TestCase):
    def setUp(self):
        self.data = snapshot()
        self.targets = self.data["expected"]
        self.proofs = self.data["evidence"]

    def pending(self, **changes):
        self.assertIs(verify_cleanup_evidence(**(self.data | changes)), ResourceCheck.PENDING)

    def test_complete_unordered_both_kinds_and_equal_times(self):
        for binding in (B, replace(B, sandbox_kind="code_exec")):
            data = snapshot(binding)
            data["evidence"] = data["evidence"][::-1]
            before = deepcopy(data)
            self.assertIs(verify_cleanup_evidence(**data), ResourceCheck.COMPLETE)
            self.assertEqual(data, before)

    def test_all_range_resources_applicable(self):
        endpoint = ResourceTarget(B, ROOT, "endpoint", True, "proxy")
        proof = ResourceEvidence(endpoint, "released", 10, REVIEW)
        data = self.data | dict(expected=(self.targets[0], endpoint, self.targets[2]),
                                evidence=(self.proofs[0], proof, self.proofs[2]))
        self.assertIs(verify_cleanup_evidence(**data), ResourceCheck.COMPLETE)

    def test_missing_duplicate_extra_and_untrusted_inputs(self):
        for key in ("expected", "evidence", "claims", "claim_evidence"):
            rows = self.data[key]
            for bad in ((), rows[1:], rows + rows[:1], rows[:2] + rows[:1], list(rows), (None,) + rows[1:]):
                self.pending(**{key: bad})
        self.pending(parent_intent_id=OTHER)
        self.pending(parent_intent_id=ZERO)
        self.pending(as_of=True)
        for index in range(3):
            claims = list(self.data["claim_evidence"])
            claims[index] = replace(claims[index], external_result=None)
            self.pending(claim_evidence=tuple(claims))

    def test_both_sides_independently_match_the_full_target(self):
        target = self.targets[0]
        for bad in (replace(B, generation=OTHER), replace(B, session_id="ses_" + "1"*26),
                    replace(B, scenario_id="scn_" + "1"*26), replace(B, sandbox_id="sbn_" + "1"*26),
                    replace(B, student_id="usr_" + "1"*26), replace(B, scenario_version=2),
                    replace(B, sandbox_kind="code_exec"), replace(B, scenario_version=True)):
            self.mismatch(replace(target, binding=bad))
        for change in (dict(parent_intent_id=OTHER), dict(kind="unknown"), dict(kind=Derived("container")),
                       dict(applicable=1), dict(applicable=None), dict(applicable=False, resource_id=None),
                       dict(resource_id=Derived(MARKER)), dict(resource_id="replacement")):
            self.mismatch(replace(target, **change))

    def mismatch(self, bad):
        self.pending(expected=(bad,) + self.targets[1:])
        self.pending(evidence=(replace(self.proofs[0], target=bad),) + self.proofs[1:])

    def test_agreeing_invalid_values_are_not_proof(self):
        for value in (None, "", "a b", "line\nbreak", "a\0", Derived(MARKER)):
            target = replace(self.targets[0], resource_id=value)
            self.pending(expected=(target,) + self.targets[1:],
                         evidence=(replace(self.proofs[0], target=target),) + self.proofs[1:])
        endpoint = replace(self.targets[1], resource_id="unexpected")
        self.pending(expected=(self.targets[0], endpoint, self.targets[2]),
                     evidence=(self.proofs[0], replace(self.proofs[1], target=endpoint), self.proofs[2]))

    def test_code_exec_cannot_claim_a_network_release(self):
        data = snapshot(replace(B, sandbox_kind="code_exec"))
        target = replace(data["expected"][2], applicable=True, resource_id="net")
        data["expected"] = data["expected"][:2] + (target,)
        data["evidence"] = data["evidence"][:2] + (ResourceEvidence(target, "released", 11, REVIEW),)
        self.pending(**data)

    def test_each_result_needs_correct_identity_time_and_conclusion(self):
        for i, proof in enumerate(self.proofs):
            opposite = "not_applicable" if proof.result == "released" else "released"
            for key, bad in (("result", (None, "pending", opposite, Derived(proof.result))),
                             ("verified_at", (9, 13, None, True, 11.0)),
                             ("verifier", (None, ZERO, OLD, NEW, OTHER, str(REVIEW)))):
                for value in bad:
                    changed = replace(proof, **{key: value})
                    self.pending(evidence=self.proofs[:i] + (changed,) + self.proofs[i+1:])

    def test_immutable_inputs_and_fail_closed_without_leaks(self):
        for obj in (self.targets[0], self.proofs[0]):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(MARKER, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, "target" if obj is self.proofs[0] else "resource_id", None)

        class BrokenInt:
            def __ne__(self, other):
                raise ValueError(MARKER)

        broken = UUID(int=42)
        object.__setattr__(broken, "int", BrokenInt())
        target = replace(self.targets[0], binding=replace(B, generation=broken))
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(expected=(target,) + self.targets[1:])
            self.pending(evidence=(object.__new__(ResourceEvidence),) + self.proofs[1:])
            self.assertIs(verify_cleanup_evidence(**self.data), ResourceCheck.COMPLETE)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual({value.value for value in ResourceCheck}, {"pending", "complete"})
