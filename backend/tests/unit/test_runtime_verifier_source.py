"""§6.9: synthetic acquisition can establish consistency, never authority."""
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, call, patch
from uuid import uuid4

from test_runtime_verifier_record import INVALID, MARKER, ROOT, UNTRUSTED, ZERO, sample

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import verifier_source as vs

REJECT = vs.LocalReview(INVALID, 0, 0, 0)


class SourceTests(unittest.TestCase):
    def setUp(self):
        self.clock = self.enterContext(patch.object(vs, "time")).monotonic_ns
        self.clock.return_value = 8000
        self.request = self.enterContext(patch.object(vs, "uuid4"))
        self.io = Mock()
        self.sources = vs.VerifierSources(self.io.inventory, self.io.page)
        self.resolve = Mock(return_value=self.sources)
        self.review = vs.LocalVerifier(self.resolve).review
        self.prepare()

    def prepare(self, kind="range", count=1):
        self.e, self.r = sample(kind)
        self.args = self.e.binding, ROOT, 10
        self.request.return_value = self.e.request_id
        self.m = vs.VerifierManifest(uuid4(), count, 8, self.e)
        self.p = vs.VerifierPage(self.m.snapshot_id, 1, count, self.r)
        self.io.inventory.return_value = self.m
        self.io.page.return_value = self.p
        self.io.reset_mock(side_effect=True)

    def test_order_and_counts(self):
        for kind in ("range", "code_exec"):
            for count in (1, 2):
                self.prepare(kind, count)
                if count == 2:
                    self.io.page.side_effect = [
                        replace(self.p, record=replace(self.r, resources=())),
                        replace(self.p, page_no=2, record=replace(self.r, claim_evidence=())),
                    ]
                result = self.review(*self.args)
                self.assertEqual(result, vs.LocalReview(UNTRUSTED, count, 2, 3))
                request = self.e.request_id
                inventory = call.inventory(request, ROOT, 8, 10)
                pages = [call.page(request, ROOT, n) for n in range(1, count + 1)]
                self.assertEqual(self.io.mock_calls, [inventory, *pages, inventory])

    def test_new_request_rejects_replay(self):
        fresh = uuid4()
        self.request.side_effect = [self.e.request_id, fresh]
        self.assertIs(self.review(*self.args).rejection, UNTRUSTED)
        self.assertEqual(self.review(*self.args), REJECT)
        self.io.inventory.assert_called_with(fresh, ROOT, 8, 10)
        self.io.page.assert_called_once()

    def test_no_reader_for_invalid_input(self):
        for args in ((None, ROOT, 10), (self.e.binding, ZERO, 10), (self.e.binding, ROOT, 8)):
            self.assertEqual(self.review(*args), REJECT)
        self.resolve.assert_not_called()
        self.assertEqual(vs.LocalVerifier(None).review(*self.args), REJECT)
        self.resolve.return_value = vs.VerifierSources(self.io.page, self.io.page)
        self.assertEqual(self.review(*self.args), REJECT)
        self.assertEqual(self.io.mock_calls, [])

    def test_withdrawal_or_replacement_stops_before_next_read(self):
        for index in range(4):
            for replacement in ((None, replace(self.sources)) if index else (None,)):
                self.io.reset_mock()
                self.resolve.side_effect = [self.sources] * index + [replacement]
                self.assertEqual(self.review(*self.args), REJECT)
                self.assertEqual(len(self.io.mock_calls), index)

    def test_replacing_resolver_even_with_identical_sources(self):
        for final in (False, True):
            with self.subTest(final=final):
                self.io.reset_mock(side_effect=True)
                self.resolve.reset_mock(side_effect=True)
                verifier = vs.LocalVerifier(self.resolve)
                replacement = Mock(return_value=self.sources)

                def swap(*args, owner=verifier, new=replacement):
                    if args or self.resolve.call_count == 4:
                        object.__setattr__(owner, "_resolve", new)
                    return self.m if args else self.sources

                callback = self.resolve if final else self.io.inventory
                callback.side_effect = swap
                self.assertEqual(verifier.review(*self.args), REJECT)
                self.assertEqual(len(self.io.mock_calls), 3 if final else 1)
                replacement.assert_not_called()

    def test_deadline_and_regression_at_every_checkpoint(self):
        for index in range(1, 8):
            for bad in (7000, 10000):
                self.io.reset_mock()
                self.clock.side_effect = [8000] * index + [bad] + [8000] * 8
                self.assertEqual(self.review(*self.args), REJECT)
                self.assertEqual(len(self.io.mock_calls), index // 2)

    def test_bad_inventory_never_reads_pages(self):
        for bad in (None, replace(self.m, snapshot_id=ZERO), replace(self.m, observed_at=9),
                    replace(self.m, page_count=6), replace(self.m, page_count=True),
                    replace(self.m, expected=replace(self.e, claims=()))):
            self.io.inventory.return_value = bad
            self.assertEqual(self.review(*self.args), REJECT)
        self.io.page.assert_not_called()

    def test_impossible_inventory_stops_before_pages(self):
        old, recent = self.e.claims
        for bad in (replace(recent, attempt_no=1), replace(recent, revoked_at=9)):
            with self.subTest(attempt=bad.attempt_no):
                self.io.reset_mock()
                self.io.inventory.return_value = replace(self.m, expected=replace(self.e, claims=(old, bad)))
                self.assertEqual(self.review(*self.args), REJECT)
                self.io.page.assert_not_called()

    def test_invalid_fragment_stops_before_any_further_read(self):
        for count in (1, 2):
            self.prepare(count=count)
            wrong = replace(self.r.resources[0], target=replace(self.r.resources[0].target, resource_id="other"))
            pending = replace(self.r.claim_evidence[1], external_result=None)
            cases = (((None,), ()), ((pending,), ()), ((), (wrong,)))
            for index, (claims, resources) in enumerate(cases):
                with self.subTest(pages=count, case=index):
                    self.io.reset_mock()
                    fragment = replace(self.r, claim_evidence=claims, resources=resources)
                    self.io.page.return_value = replace(self.p, record=fragment)
                    self.assertEqual(self.review(*self.args), REJECT)
                    self.assertEqual(len(self.io.mock_calls), 2)

    def test_manifest_drift_after_pages(self):
        reordered = replace(self.e, claims=self.e.claims[::-1])
        for last in (None, replace(self.m, snapshot_id=uuid4()), replace(self.m, expected=reordered)):
            self.io.inventory.side_effect = [self.m, last]
            self.assertEqual(self.review(*self.args), REJECT)

    def test_missing_repeated_or_mixed_page(self):
        self.prepare(count=2)
        first = replace(self.p, record=replace(self.r, resources=()))
        last = replace(self.p, page_no=2, record=replace(self.r, claim_evidence=()))
        for bad in (None, replace(last, page_no=1), replace(last, page_count=1),
                    replace(last, snapshot_id=uuid4()), replace(last, record=replace(last.record, resources=()))):
            self.io.page.side_effect = [first, bad]
            self.assertEqual(self.review(*self.args), REJECT)

    def test_bad_record_or_unresolved_history(self):
        recent, old = self.r.claim_evidence
        resource, *others = self.r.resources
        wrong = replace(resource, target=replace(resource.target, parent_intent_id=self.e.binding.generation))
        for record in (replace(self.r, request_id=uuid4()), replace(self.r, parent_intent_id=self.e.binding.generation),
                       replace(self.r, binding=replace(self.e.binding, generation=ROOT)),
                       replace(self.r, resources=(wrong, *others)),
                       replace(self.r, claim_evidence=(recent, replace(old, external_result=None)))):
            self.io.page.return_value = replace(self.p, record=record)
            self.assertEqual(self.review(*self.args), REJECT)

    def test_no_hostile_comparison(self):
        touched = Mock()

        class Trap(int):
            __eq__ = __ne__ = __le__ = __ge__ = touched

        self.io.page.return_value = replace(self.p, page_no=Trap(1))
        self.assertEqual(self.review(*self.args), REJECT)
        self.io.page.return_value = self.p
        bad = replace(self.e.claims[0], epoch=Trap(1))
        other = replace(self.e, claims=(bad, self.e.claims[1]))
        self.io.inventory.side_effect = [self.m, replace(self.m, expected=other)]
        self.assertEqual(self.review(*self.args), REJECT)
        touched.assert_not_called()

    def test_source_exception_does_not_escape(self):
        output = io.StringIO()
        self.io.page.side_effect = RuntimeError(MARKER)
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            self.assertEqual(self.review(*self.args), REJECT)
        self.assertEqual(output.getvalue(), "")
        self.io.inventory.assert_called_once()
