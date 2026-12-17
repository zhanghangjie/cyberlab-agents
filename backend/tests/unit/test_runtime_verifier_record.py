"""§6.8: only synthetic records, never a trusted source."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import verifier_record as vr
    from cyberlab.sandbox_manager.cleanup_evidence import ResourceEvidence, ResourceTarget
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, ROOT, SM, OLD, NEW, REVIEW, INTENT = (UUID(int=i) for i in range(8))
MARKER = "synthetic-private"
INVALID, UNTRUSTED = vr.VerifierRejection.INVALID, vr.VerifierRejection.UNTRUSTED


def sample(kind="range"):
    suffix = "_" + "0" * 26
    b = RuntimeBinding("ses" + suffix, "sbn" + suffix, kind, "usr" + suffix, "scn" + suffix, 1, GEN)
    first = ClaimRecord(b, INTENT, "container", 0, 1, 0, 1, OLD)
    last = ClaimRecord(b, INTENT, "container", 0, 2, 3, 4, NEW)
    history = (ClaimEvidence(last, "fenced", 5, REVIEW, "ended", 6, REVIEW),
               ClaimEvidence(first, "stopped", 2, REVIEW, "not_executed", 3, REVIEW))
    network = kind == "range"
    targets = (ResourceTarget(b, ROOT, "container", True, MARKER),
               ResourceTarget(b, ROOT, "endpoint", False, None),
               ResourceTarget(b, ROOT, "network", network, "net" if network else None))
    resources = tuple(ResourceEvidence(t, "released" if t.applicable else "not_applicable", 7, REVIEW)
                      for t in reversed(targets))
    request = uuid4()
    expected = vr.VerifierExpectation(request, b, ROOT, 8, 10, SM, REVIEW, (first, last), targets)
    record = vr.VerifierRecord(1, request, b, ROOT, 8, REVIEW, history, resources)
    return expected, deepcopy(record)


class VerifierTests(unittest.TestCase):
    def setUp(self):
        self.e, self.r = sample()

    def invalid(self, **changes):
        self.assertIs(vr.inspect_verifier_record(self.e, replace(self.r, **changes), 9), INVALID)

    def test_complete_still_untrusted(self):
        self.assertEqual({v.value for v in vr.VerifierRejection}, {"invalid", "untrusted"})
        for kind in ("range", "code_exec"):
            e, r = sample(kind)
            before = deepcopy((e, r))
            for now in (8, 9):
                self.assertIs(vr.inspect_verifier_record(e, r, now), UNTRUSTED)
            self.assertEqual((e, r), before)
            for obj in (e, r):
                self.assertFalse(hasattr(obj, "__dict__"))
                self.assertNotIn(MARKER, repr(obj))
                with self.assertRaises(FrozenInstanceError):
                    obj.binding = None

    def test_envelope_and_replay(self):
        e, r = self.e, self.r
        for missing in (None, {}, (), object()):
            self.assertIs(vr.inspect_verifier_record(missing, r, 9), INVALID)
            self.assertIs(vr.inspect_verifier_record(e, missing, 9), INVALID)
        for field, values in (
            ("version", (0, 2, 1.0, True)), ("request_id", (ZERO, uuid4(), str(e.request_id))),
            ("parent_intent_id", (ZERO, GEN)), ("verifier", (ZERO, GEN)),
            ("binding", (None, replace(e.binding, generation=ROOT))),
            ("observed_at", (7, 10, 8.0, True)),
        ):
            for value in values:
                self.invalid(**{field: value})
        for bad in (ZERO, GEN, UUID(int=1, version=1)):
            self.assertIs(vr.inspect_verifier_record(replace(e, request_id=bad),
                          replace(r, request_id=bad), 9), INVALID)
        for changes in (dict(started_at=-1), dict(started_at=True), dict(deadline=10.0),
                        dict(sm_id=ZERO), dict(request_id=uuid4()), dict(deadline=9)):
            self.assertIs(vr.inspect_verifier_record(replace(e, **changes), r, 9), INVALID)
        for now in (7, 10, 11, True, 9.0):
            self.assertIs(vr.inspect_verifier_record(e, r, now), INVALID)

    def test_inventory(self):
        e, r = self.e, self.r
        for obj, fields in ((e, ("claims", "targets")), (r, ("claim_evidence", "resources"))):
            for name in fields:
                rows = getattr(obj, name)
                for bad in ((), rows[:-1], rows[1:] + rows[1:2], rows + rows, list(rows), (None,) + rows[1:]):
                    changed = replace(obj, **{name: bad})
                    args = (changed, r) if obj is e else (e, changed)
                    self.assertIs(vr.inspect_verifier_record(*args, 9), INVALID)
        last, old = r.claim_evidence
        self.invalid(claim_evidence=(last, replace(old, external_result=None)))
        resource, *rest = r.resources
        for time in (5, 9):
            self.invalid(resources=(replace(resource, verified_at=time), *rest))
        for target in (replace(resource.target, parent_intent_id=GEN),
                       replace(resource.target, binding=replace(e.binding, generation=ROOT))):
            self.invalid(resources=(replace(resource, target=target), *rest))

    def test_all_executors_and_sm_excluded(self):
        e, r = self.e, self.r
        last, old = r.claim_evidence
        for actor in (SM, OLD, NEW):
            self.assertIs(vr.inspect_verifier_record(replace(e, verifier=actor),
                          replace(r, verifier=actor), 9), INVALID)
            for field in ("revocation_verifier", "external_verifier"):
                self.invalid(claim_evidence=(replace(last, **{field: actor}), old))
            self.invalid(resources=(replace(r.resources[0], verifier=actor), *r.resources[1:]))

    def test_no_untrusted_comparison_or_hash(self):
        calls = []

        class Trap:
            def touch(self, *args):
                calls.append(True)
                raise RuntimeError(MARKER)

            __eq__ = __ne__ = __hash__ = __lt__ = __le__ = __gt__ = __ge__ = touch

        class FakeUUID(Trap, UUID):
            pass

        class Extra(vr.VerifierRecord):
            __slots__ = ("extra",)

        class FakeTuple(tuple):
            __iter__ = Trap.touch

        trap = Trap()
        self.invalid(request_id=FakeUUID(int=self.e.request_id.int))
        bad_uuid = uuid4()
        object.__setattr__(bad_uuid, "int", trap)
        self.invalid(verifier=bad_uuid)
        self.invalid(binding=replace(self.e.binding, generation=trap))
        self.invalid(binding=replace(self.e.binding, scenario_version=trap))
        self.invalid(version=trap)
        self.invalid(resources=trap)
        self.invalid(resources=FakeTuple(self.r.resources))
        self.invalid(observed_at=trap)
        last, old = self.r.claim_evidence
        self.invalid(claim_evidence=(replace(last, record=replace(last.record, executor=trap)), old))
        self.invalid(claim_evidence=(replace(last, external_verifier=trap), old))
        first, *rest = self.r.resources
        self.invalid(resources=(replace(first, target=replace(first.target, kind=trap)), *rest))
        extra = Extra(*(getattr(self.r, name) for name in vr.VerifierRecord.__slots__))
        object.__setattr__(extra, "extra", trap)
        self.assertIs(vr.inspect_verifier_record(self.e, extra, 9), INVALID)
        self.assertEqual(calls, [])

    def test_exception_is_silent(self):
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            with patch.object(vr, "verify_cleanup_evidence", side_effect=RuntimeError(MARKER)) as check:
                self.invalid()
                check.assert_called_once_with(self.e.binding, ROOT, self.e.targets, self.r.resources,
                                              self.e.claims, self.r.claim_evidence, 8)
        self.assertEqual(output.getvalue(), "")
