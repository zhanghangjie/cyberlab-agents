"""§6.10: a joint consistency check still refuses authority."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from test_runtime_stop_release import NOW, T, release, released, stopped

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import verifier_stop_release as joint

INVALID = joint.VerifierRejection.INVALID
UNTRUSTED = joint.VerifierRejection.UNTRUSTED


def verifier_pair(binding=release.B, root=release.ROOT, first_check=T):
    data = released(first_check=first_check)
    request = uuid4()
    claim = replace(data["claims"][0], binding=binding)
    evidence = replace(data["claim_evidence"][0], record=replace(claim))
    targets = tuple(replace(t, binding=binding, parent_intent_id=root) for t in data["targets"])
    resources = tuple(replace(r, target=replace(t)) for r, t in zip(data["resources"], targets, strict=True))
    expected = joint.VerifierExpectation(
        request, binding, root, T, NOW + 1, uuid4(), release.CHECK, (claim,), targets,
    )
    record = joint.VerifierRecord(
        1, request, replace(binding), root, NOW, release.CHECK, (evidence,), resources,
    )
    return expected, record


class VerifierStopTests(unittest.TestCase):
    def setUp(self):
        self.expected, self.record = verifier_pair()
        self.stop = stopped()
        self.lifecycle = self.stop | released()

    def inspect(self, **changes):
        data = self.lifecycle
        args = {**self.stop, "release": data["expected"], "commits": data["commits"],
                "visible": data["visible"], "expected": self.expected, "record": self.record, "as_of": NOW}
        return joint.inspect_stopped_release(**(args | changes))

    def test_original_details_and_one_cutoff(self):
        with (
            patch.object(joint, "inspect_verifier_record", wraps=joint.inspect_verifier_record) as first,
            patch.object(joint, "verify_stopped_release", wraps=joint.verify_stopped_release) as second,
        ):
            self.assertIs(self.inspect(), UNTRUSTED)
        first.assert_called_once_with(self.expected, self.record, NOW)
        second.assert_called_once()
        details = self.expected.targets, self.record.resources, self.expected.claims, self.record.claim_evidence
        for actual, original in zip(second.call_args.args[6:10], details, strict=True):
            self.assertIs(actual, original)
        self.assertEqual(second.call_args.args[10], NOW)

    def test_individually_consistent_but_incompatible(self):
        self.assertIs(joint.verify_stopped_release(**self.lifecycle), joint.ReleaseCheck.COMPLETE)
        for expected, record in (
            verifier_pair(binding=replace(release.B, generation=uuid4())),
            verifier_pair(root=uuid4()),
            verifier_pair(first_check=T + 12),
        ):
            self.assertIs(joint.inspect_verifier_record(expected, record, NOW), UNTRUSTED)
            self.assertIs(self.inspect(expected=expected, record=record), INVALID)

    def test_invalid_verifier_short_circuits(self):
        with patch.object(joint, "verify_stopped_release") as second:
            for invalid in (
                {"expected": None}, {"record": None}, {"as_of": NOW + 1}, {"as_of": NOW - 1},
                {"as_of": True}, {"record": replace(self.record, observed_at=T + 1)},
                {"record": replace(self.record, request_id=uuid4())},
                {"expected": replace(self.expected, sm_id=release.CHECK)},
            ):
                self.assertIs(self.inspect(**invalid), INVALID)
            second.assert_not_called()

    def test_incomplete_release_and_summary_substitution(self):
        for key in ("snapshot", "history", "visible", "commits"):
            self.assertIs(self.inspect(**{key: None}), INVALID)
        self.assertIs(self.inspect(expected=UNTRUSTED), INVALID)
        self.assertIs(self.inspect(record=3), INVALID)
        with patch.object(joint, "verify_stopped_release", return_value="complete"):
            self.assertIs(self.inspect(), INVALID)

    def test_lookalikes_do_not_trigger_comparison(self):
        calls = []

        class Trap(int):
            def touch(self, *args):
                calls.append(True)
                raise RuntimeError

            __eq__ = __ne__ = __le__ = __hash__ = touch

        bad = replace(release.B, scenario_version=Trap(1))
        self.assertIs(self.inspect(record=replace(self.record, binding=bad)), INVALID)
        self.assertIs(self.inspect(release=replace(self.lifecycle["expected"], binding=bad)), INVALID)
        self.assertEqual(calls, [])

    def test_internal_failures_remain_private(self):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            for name in ("inspect_verifier_record", "verify_stopped_release"):
                with patch.object(joint, name, side_effect=RuntimeError("synthetic-private")) as failure:
                    self.assertIs(self.inspect(), INVALID)
                    failure.assert_called_once()
        self.assertEqual(output.getvalue(), "")
