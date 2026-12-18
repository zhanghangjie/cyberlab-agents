"""§3.10.20–21: read only independently registered synthetic lifecycle cases."""
import asyncio
import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import test_runtime_provision_recovery as recovery
import test_runtime_renewal_chain as chain
import test_runtime_renewal_replay as replay
import test_runtime_restart_evidence as restart
import test_runtime_startup as start
import test_runtime_stop_evidence as stop

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import lifecycle_service as ls

KEY = ls.LifecycleKey(recovery.B, recovery.INTENT, "provision", recovery.CALLER, recovery.REF)
DEADLINE = recovery.LIMIT_NS
P, S = ls.ProvisionCheck, ls.StartCheck


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for module in (recovery.rt, recovery.pr, ls):
            self.clock = self.enterContext(patch.object(module, "time")).monotonic_ns
            self.clock.return_value = 10
        self.calls, self.intents = [], []
        self.outcome = "ended"
        self.transform = lambda row: row
        self.source = ls.LifecycleSource(self.read, self.observe, self.reread)
        self.service = ls.LifecycleService(self.resolve)

    def resolve(self, intent):
        self.intents.append(intent)
        return self.source

    def read(self, mode, request):
        self.calls.append((mode, request))
        if mode == "provision":
            data = ls.StartCase(start.origin(), start.snapshot(), start.D + 20)
        else:
            data = ls.RecoveryCase(recovery.origin(), recovery.BOX, recovery.view(request, outcome=self.outcome))
        return self.transform(ls.LifecycleRead(request, replace(KEY), data))

    async def observe(self, query):
        self.calls.append(("observe", query))
        return recovery.present(query) if self.outcome == "ended" else recovery.absent(query)

    async def reread(self, request):
        self.calls.append(("reread", request))
        return recovery.view(request, outcome=self.outcome)

    def test_original_result_no_observation_or_cache(self):
        for _ in range(2):
            self.assertIs(self.service.provision(KEY), S.READY_RECORDED)
        self.assertEqual([mode for mode, _ in self.calls], ["provision"] * 2)
        self.assertNotEqual(self.calls[0][1], self.calls[1][1])
        self.assertEqual(self.intents, [KEY.intent_id] * 6)
        self.clock.assert_not_called()

    def test_provision_needs_no_async_sources_but_rechecks_before_output(self):
        self.source = ls.LifecycleSource(self.read, None, None)
        self.assertIs(self.service.provision(KEY), S.READY_RECORDED)
        sequence = iter([self.source, self.source, None])
        self.assertIs(ls.LifecycleService(lambda intent: next(sequence)).provision(KEY), S.PENDING)

    async def test_both_recovery_candidates_and_read_scope(self):
        for outcome, expected in (("ended", P.ENDED_MATCH), ("not_executed", P.NOT_EXECUTED_ABSENT)):
            self.outcome = outcome
            self.calls, self.intents = [], []
            self.assertIs(await self.service.recover(KEY, DEADLINE), expected)
            self.assertEqual(self.intents, [KEY.intent_id] * 7)
            self.assertEqual([mode for mode, _ in self.calls], ["recover", "observe", "reread"])
            first, query, last = (value for _, value in self.calls)
            self.assertIs(type(query), ls.ObservationQuery)
            self.assertEqual(query.container_id, recovery.BOX)
            self.assertEqual(len({first, query.request_id, last}), 3)
            self.assertEqual(first.version, 4)

    async def test_invalid_key_or_expiry_zero_reads(self):
        for key in (None, replace(KEY, operation=start.Text("provision")), replace(KEY, intent_id=start.ZERO),
                    replace(KEY, binding=replace(KEY.binding, sandbox_kind="code_exec")),
                    replace(KEY, caller=True), replace(KEY, request_ref=None), replace(KEY, operation="renew")):
            self.assertIs(self.service.provision(key), S.PENDING)
            self.assertIs(await self.service.recover(key, DEADLINE), P.PENDING)
        for deadline in (10, 9, True, None, float(DEADLINE)):
            self.assertIs(await self.service.recover(KEY, deadline), P.PENDING)
        self.assertEqual((self.intents, self.calls), ([], []))

    async def test_old_read_wrong_registration_and_origin(self):
        for transform in (
            lambda row: None, lambda row: replace(row, read_id=uuid4()),
            lambda row: replace(row, key=replace(KEY, caller=uuid4())),
            lambda row: replace(row, key=replace(KEY, binding=replace(KEY.binding, generation=uuid4()))),
            lambda row: replace(row, key=replace(KEY, binding=replace(KEY.binding, scenario_version=True))),
            lambda row: replace(row, data=replace(row.data, origin=replace(row.data.origin, request_ref=uuid4()))),
            lambda row: replace(row, data=None),
        ):
            self.transform = transform
            self.assertIs(self.service.provision(KEY), S.PENDING)
            self.assertIs(await self.service.recover(KEY, DEADLINE), P.PENDING)
        for change in (dict(container_id="other"), dict(before=recovery.view())):
            self.transform = lambda row: replace(row, data=replace(row.data, **change))
            self.assertIs(await self.service.recover(KEY, DEADLINE), P.PENDING)
        self.assertFalse(any(mode in ("observe", "reread") for mode, _ in self.calls))

    async def test_revoked_or_replaced_at_each_boundary(self):
        for index in range(7):
            # A different valid object is only a replacement after the first source has been pinned.
            for changed in ((None, replace(self.source)) if index else (None,)):
                self.calls.clear()
                sequence = iter([self.source] * index + [changed])
                service = ls.LifecycleService(lambda intent: next(sequence))
                self.assertIs(await service.recover(KEY, DEADLINE), P.PENDING)
                self.assertEqual(len(self.calls), (index + 1) // 2)

    async def test_swapped_fields_same_source(self):
        for name in ("read", "observe", "reread", "_resolve"):
            self.source = ls.LifecycleSource(self.read, self.observe, self.reread)

            def swap(row):
                if name == "_resolve":
                    service._resolve = self.resolve
                else:
                    object.__setattr__(self.source, name, getattr(self, name))
                return row

            self.transform = swap
            service = ls.LifecycleService(self.resolve)
            self.assertIs(await service.recover(KEY, DEADLINE), P.PENDING)
        self.assertEqual([mode for mode, _ in self.calls], ["recover"] * 4)

    async def test_clock_regression_or_expiry_after_observation_and_before_output(self):
        for boundary in (4, 7):
            for invalid in (9, DEADLINE):
                self.calls.clear()
                self.intents.clear()
                self.clock.side_effect = lambda: invalid if len(self.intents) >= boundary else 10
                self.assertIs(await self.service.recover(KEY, DEADLINE), P.PENDING)
                self.assertEqual(len(self.calls), 2 if boundary == 4 else 3)

    async def test_caller_cancellation_survives_reader_suppression(self):
        entered = asyncio.Event()

        async def wait(query):
            entered.set()
            try:
                await asyncio.Future()
            except asyncio.CancelledError:
                return recovery.present(query)

        self.source = replace(self.source, observe=wait)
        task = asyncio.create_task(self.service.recover(KEY, DEADLINE))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(len(self.calls), 1)

    async def test_fail_closed_without_output(self):
        def fail(*args):
            raise ValueError(recovery.BOX)

        original, output = self.source, io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            for field in ("read", "observe", "reread"):
                for bad in (None, fail, object()):
                    self.calls.clear()
                    self.source = replace(original, **{field: bad})
                    self.assertIs(await self.service.recover(KEY, DEADLINE), P.PENDING)
                    if field == "reread" and bad is None:
                        self.assertEqual([mode for mode, _ in self.calls], ["recover"])
            self.assertIs(ls.LifecycleService(fail).provision(KEY), S.PENDING)
        self.assertEqual(output.getvalue(), "")


R = ls.RestartCheck
RENEW = replace(KEY, operation="renew")
DESTROY = replace(KEY, operation="destroy", intent_id=stop.STOP)
RECONCILE = replace(KEY, operation="reconcile", intent_id=stop.OTHER)


def renewal_case():
    data = replay.history()
    proof = ls.RenewalEvidence(data["commits"], data["visible"])
    return ls.RenewalCase(data["expected"], proof, data["as_of"])


def stop_case():
    return ls.RestartCase(stop.origin(), stop.sample(), stop.history(stop.sample(4)), stop.LATE)


class LifecycleHistoryTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.source = ls.LifecycleSource(self.read, self.unexpected, self.unexpected)
        self.service = ls.LifecycleService(lambda intent: self.source)

    def unexpected(self, query):
        self.calls.append("unexpected")
        raise AssertionError("unexpected async reader call")

    def read(self, mode, request):
        self.calls.append(mode)
        return ls.LifecycleRead(request, self.registered, self.data)

    def verify(self, key, case, result, registered=None):
        self.calls.clear()
        self.registered = replace(key) if registered is None else registered
        self.data = case
        self.assertIs(getattr(self.service, key.operation)(key), result)
        self.assertEqual(self.calls, [key.operation])

    def test_renew_replays_only_bound_history_even_after_expiry(self):
        case = renewal_case()
        self.assertGreater(case.as_of, case.expected.after.lease_expires_at)
        self.verify(RENEW, case, replay.OK)
        for name in ("intent_id", "caller", "request_ref"):
            other = replace(RENEW, **{name: uuid4()})
            self.verify(other, case, replay.WAIT)
            self.verify(RENEW, case, replay.WAIT, registered=other)
        for evidence in (None, object(), replace(case.evidence, commits=()), replace(case.evidence, visible=None)):
            self.verify(RENEW, replace(case, evidence=evidence), replay.WAIT)
        self.verify(RENEW, replace(case, as_of=True), replay.WAIT)
        self.verify(RENEW, stop_case(), replay.WAIT)

    def test_destroy_requires_first_intent_not_later_competitor(self):
        case = stop_case()
        self.verify(DESTROY, case, R.STOP_RECORDED)
        self.verify(replace(DESTROY, intent_id=stop.OTHER), case, R.PENDING)
        later = stop.sample(stop_reason="ttl", stop_intent_id=stop.OTHER)
        for bad in (replace(case, snapshot=later), replace(case, history=stop.history(later)),
                    replace(case, history=stop.StopHistory((), ())), replace(case, history="no_renewals")):
            self.verify(DESTROY, bad, R.PENDING)
            self.verify(RECONCILE, bad, R.PENDING)
        self.verify(DESTROY, case, R.PENDING, registered=replace(DESTROY, caller=uuid4()))

    def test_stopped_reconciliation_never_walks_lease_chain(self):
        case = stop_case()
        with patch.object(ls, "check_renewal_chain", wraps=ls.check_renewal_chain) as renewals:
            self.verify(RECONCILE, case, R.STOP_RECORDED)
            self.verify(replace(RECONCILE, intent_id=stop.STOP), case, R.PENDING)
            for history in (None, chain.history(chain.ONE, chain.TWO), "no_renewals"):
                self.verify(RECONCILE, replace(case, history=history), R.PENDING)
            renewals.assert_not_called()

    def test_no_renewals_requires_explicit_confirmation_and_initial_projection(self):
        for pair, same in restart.PAIRS:
            for seconds, result in ((2, same), (51, R.HEARTBEAT), (121, R.TTL)):
                now = restart.T0 + seconds * restart.S
                case = ls.RestartCase(restart.original(pair), restart.snapshot(now, pair), "no_renewals", now)
                self.verify(RECONCILE, case, result)
                for history in (None, "", restart.Text("no_renewals"), stop.history(), chain.history()):
                    self.verify(RECONCILE, replace(case, history=history), R.PENDING)
                self.verify(DESTROY, case, R.PENDING)

    def test_renewal_chain_must_match_latest_locked_lease_no_fallback(self):
        for pair, same in restart.PAIRS:
            history = chain.history(chain.ONE, chain.TWO, pair=pair)
            for seconds, result in ((121, same), (131, R.HEARTBEAT), (201, R.TTL)):
                now = seconds * chain.S
                case = ls.RestartCase(chain.original(pair), chain.snapshot(now, pair), history, now)
                self.verify(RECONCILE, case, result)
                for bad in (None, "no_renewals", chain.history(chain.ONE, pair=pair),
                            replace(history, entries=history.entries[-1:])):
                    self.verify(RECONCILE, replace(case, history=bad), R.PENDING)
                stale = chain.snapshot(now, pair, activity=50, committed=65, tx=history.entries[0].visible.tx)
                self.verify(RECONCILE, replace(case, snapshot=stale), R.PENDING)
                self.verify(RECONCILE, replace(case, as_of=now+1), R.PENDING)

    def test_pending_projection_stops_before_history(self):
        case = stop_case()
        stale = replace(case, as_of=case.as_of + 1)
        with patch.object(ls, "check_stop_evidence", wraps=ls.check_stop_evidence) as stops:
            self.verify(RECONCILE, stale, R.PENDING)
            stops.assert_not_called()

    def test_generation_and_request_mismatch(self):
        for key, data, pending in ((RENEW, renewal_case(), replay.WAIT),
                                   (DESTROY, stop_case(), R.PENDING), (RECONCILE, stop_case(), R.PENDING)):
            self.verify(replace(key, binding=replace(key.binding, generation=uuid4())), data, pending)
            self.verify(key, data, pending, registered=replace(key, request_ref=uuid4()))

    def test_authority_loss_and_replacement_including_before_return(self):
        self.data = stop_case()
        for key in (DESTROY, RECONCILE):
            self.registered = replace(key)
            for index in range(3):
                for changed in ((None, replace(self.source)) if index else (None,)):
                    self.calls.clear()
                    sources = iter([self.source] * index + [changed])
                    service = ls.LifecycleService(lambda intent: next(sources))
                    self.assertIs(getattr(service, key.operation)(key), R.PENDING)
                    self.assertEqual(self.calls, [key.operation] if index else [])

    def test_read_exceptions_do_not_escape(self):
        def fail(mode, request):
            raise RuntimeError(recovery.BOX)

        self.source = replace(self.source, read=fail)
        output = io.StringIO()
        with redirect_stdout(output), redirect_stderr(output), self.assertNoLogs():
            self.assertIs(self.service.renew(RENEW), replay.WAIT)
            self.assertIs(self.service.destroy(DESTROY), R.PENDING)
            self.assertIs(self.service.reconcile(RECONCILE), R.PENDING)
        self.assertEqual(output.getvalue(), "")
