"""§6.11: two local synthetic paths, no authority even on a perfect match."""
import io
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from test_runtime_verifier_record import INVALID, MARKER, ROOT, UNTRUSTED, ZERO, sample

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import local_verifier_sources as local
    from cyberlab.sandbox_manager import verifier_source as vs

REJECT = vs.LocalReview(INVALID, 0, 0, 0)
COMPLETE = vs.LocalReview(UNTRUSTED, 5, 2, 3)


class LocalSourcesTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(vs, "time")).monotonic_ns.return_value = 8000
        self.requests = self.enterContext(patch.object(vs, "uuid4"))
        self.pair = local.SourcePair(self.inventory, self.observe)
        self.adapter = local.LocalVerifierSources(self.resolve)
        self.prepare()

    def prepare(self, kind="range"):
        self.expected, self.record = sample(kind)
        self.requests.return_value = self.expected.request_id
        self.args = self.expected.binding, ROOT, 10
        snapshot = uuid4()
        self.first = self.last = vs.VerifierManifest(snapshot, 5, 8, self.expected)
        self.observation = local.ObservationSnapshot(snapshot, self.record)
        self.calls, self.reads = [], 0

    def resolve(self):
        self.reads += 1
        return self.pair

    def inventory(self, request, root, start, end):
        self.calls.append((request, root, start, end))
        return self.first if len(self.calls) == 1 else self.last

    def observe(self, request, root):
        self.calls.append((request, root))
        return self.observation

    def test_order_each_fragment_and_fresh_request(self):
        previous = None
        for kind in ("range", "code_exec"):
            self.prepare(kind)
            request = self.expected.request_id
            self.assertNotEqual(request, previous)
            previous = request
            with patch.object(vs, "_page", wraps=vs._page) as check:
                self.assertEqual(self.adapter.review(*self.args), COMPLETE)
            inventory = (request, ROOT, 8, 10)
            self.assertEqual(self.calls, [inventory, (request, ROOT), inventory])
            self.assertEqual(self.reads, 8)
            pages = [call.args[0] for call in check.call_args_list]
            fragments = [replace(self.record, claim_evidence=(c,), resources=()) for c in self.record.claim_evidence]
            fragments += [replace(self.record, claim_evidence=(), resources=(r,)) for r in self.record.resources]
            self.assertEqual(pages, [vs.VerifierPage(self.observation.snapshot_id, i, 5, fragment)
                                     for i, fragment in enumerate(fragments, 1)])
        self.assertEqual(self.requests.call_count, 2)

    def test_zero_reads_invalid_and_expired(self):
        for args in ((None, ROOT, 10), (self.expected.binding, ZERO, 10), (self.expected.binding, ROOT, 8)):
            self.assertEqual(self.adapter.review(*args), REJECT)
        self.assertEqual((self.calls, self.reads), ([], 0))

    def test_distinct_sources_required(self):
        for pair in (None, object(), local.SourcePair(self.inventory, self.inventory),
                     local.SourcePair(self.pair.inventory, self.pair.inventory)):
            self.assertEqual(local.LocalVerifierSources(lambda: pair).review(*self.args), REJECT)
        self.assertEqual(self.calls, [])

    def test_missing_and_failing_resolver(self):
        def fail():
            raise ValueError(MARKER)

        for resolver in (None, fail):
            self.assertEqual(local.LocalVerifierSources(resolver).review(*self.args), REJECT)
        self.assertEqual(self.calls, [])

    def test_revoke_or_replace_including_final_resolution(self):
        for index in range(1, 8):
            for replacement in (None, replace(self.pair)):
                self.calls.clear()
                sequence = iter([self.pair] * index + [replacement])
                adapter = local.LocalVerifierSources(lambda: next(sequence))
                self.assertEqual(adapter.review(*self.args), REJECT)
                self.assertEqual(len(self.calls), 1 if index == 1 else 2 if index < 7 else 3)

    def test_swap_function_or_resolver_on_same_objects(self):
        for name in ("observe", "inventory", "_resolve"):
            self.calls.clear()
            pair = replace(self.pair)

            def resolve():
                if self.calls:
                    if name == "_resolve":
                        adapter._resolve = lambda: pair
                    else:
                        object.__setattr__(pair, name, getattr(self, name))
                return pair

            adapter = local.LocalVerifierSources(resolve)
            self.assertEqual(adapter.review(*self.args), REJECT)
            self.assertEqual(len(self.calls), 1)

    def test_inventory_count_before_observation_and_final_reread(self):
        for count in (True, 5.0, 4, 6):
            self.calls.clear()
            self.first = replace(self.last, page_count=count)
            self.assertEqual(self.adapter.review(*self.args), REJECT)
            self.assertEqual(len(self.calls), 1)
        self.prepare()
        self.last = replace(self.first, snapshot_id=uuid4())
        self.assertEqual(self.adapter.review(*self.args), REJECT)
        self.assertEqual(len(self.calls), 3)

    def test_bad_snapshot_never_reaches_second_inventory(self):
        r, good = self.record, self.observation
        records = (None, replace(r, parent_intent_id=uuid4()), replace(r, request_id=uuid4()),
                   replace(r, binding=replace(r.binding, generation=uuid4())), replace(r, observed_at=7),
                   replace(r, claim_evidence=list(r.claim_evidence)), replace(r, resources=list(r.resources)),
                   replace(r, resources=r.resources[:-1]), replace(r, resources=r.resources * 2),
                   replace(r, claim_evidence=r.claim_evidence[:1] * 2))
        for bad in (None, object(), replace(good, snapshot_id=uuid4()), *(replace(good, record=x) for x in records)):
            self.calls.clear()
            self.observation = bad
            self.assertEqual(self.adapter.review(*self.args), REJECT)
            self.assertEqual(len(self.calls), 2)

    def test_reentry_and_concurrent_review_do_not_read_or_disturb_first(self):
        later = []

        def observe(request, root):
            later.append(adapter.review(*self.args))
            later.append(pool.submit(adapter.review, *self.args).result(timeout=2))
            return self.observe(request, root)

        self.pair = replace(self.pair, observe=observe)
        adapter = self.adapter
        with ThreadPoolExecutor(max_workers=1) as pool:
            self.assertEqual(adapter.review(*self.args), COMPLETE)
        self.assertEqual(later, [REJECT, REJECT])
        self.assertEqual((self.reads, len(self.calls), self.requests.call_count), (8, 3, 1))

    def test_failure_releases_without_leak_or_cached_observation(self):
        def fail(*args):
            raise RuntimeError(MARKER)

        original, old = self.pair, self.observation
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            for name in ("inventory", "observe"):
                self.pair = replace(original, **{name: fail})
                self.assertEqual(self.adapter.review(*self.args), REJECT)
        self.assertEqual(output.getvalue(), "")
        self.pair = original
        self.prepare()
        self.observation = replace(self.observation, record=old.record)
        self.assertEqual(self.adapter.review(*self.args), REJECT)
        self.prepare()
        self.assertEqual(self.adapter.review(*self.args), COMPLETE)
