"""§3.10.9: synthetic interrupted provision, one observation and a fresh committed read."""
import asyncio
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
    from cyberlab.sandbox_manager import provision_recovery as pr, runtime as rt
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.startup import StartOrigin, StartRecord, StartSnapshot

GEN, INTENT, CALLER, REF, TX, WRITER, READER, OLD, NEW, CHECK, FIRST, OTHER = (UUID(int=i) for i in range(1, 13))
ID, BOX = "0" * 26, "private-synthetic-box"
B = rt.RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)
T, LIMIT_NS = 9_000_000_000, 2_000_000_000
P = pr.ProvisionCheck


def origin():
    return StartOrigin(B, INTENT, "provision", CALLER, REF, T, 1)


def view(request=FIRST, at=T+10, outcome="ended", commit=T+5, status="claimed", tx=TX, **changes):
    def record():
        return StartRecord(origin(), status, "provisioning", None, None, commit, tx)

    def claim(epoch):
        start, actor = (T, OLD) if epoch == 1 else (T+4, NEW)
        return replace(ClaimRecord(B, INTENT, "container", 0, epoch, start, start+2, actor), **changes)

    start = StartSnapshot(record(), record(), WRITER, READER, at, None)
    claims = (claim(3), claim(1))
    proofs = (ClaimEvidence(claim(1), "stopped", T+2, CHECK, "not_executed", T+4, CHECK),
              ClaimEvidence(claim(3), "fenced", T+6, CHECK, outcome, T+7, CHECK))
    return pr.ProvisionView(request, BOX, start, claims, proofs, at)


def present(query):
    return rt.ObservationSample(query.request_id, BOX, 10, "present", B)


def absent(query):
    return rt.ObservationSample(query.request_id, BOX, 10, "absent", None)


class ProvisionTests(unittest.IsolatedAsyncioTestCase):
    async def verify(self, before, expected=P.PENDING, calls=2, reply=present, fresh=view,
                     times=(12, 13), deadline=LIMIT_NS):
        trace = []

        async def observe(query):
            trace.append(("observe", query.container_id))
            return reply(query)

        async def reread(request):
            trace.append(("read", request))
            return fresh(request)

        recovery = pr.ProvisionRecovery(rt.ReadOnlyRangeRuntime(observe), reread)
        with patch.object(rt, "time") as clock, patch.object(pr, "time") as budget:
            clock.monotonic_ns.side_effect = (9, 11)
            budget.monotonic_ns.side_effect = times
            actual = await recovery.check(origin(), BOX, before, deadline)
        self.assertIs(actual, expected)
        self.assertEqual([name for name, _ in trace], ["observe", "read"][:calls])
        if calls:
            self.assertEqual(trace[0][1], BOX)
        if calls == 2:
            self.assertIs(type(trace[1][1]), UUID)
            self.assertEqual(trace[1][1].version, 4)
            self.assertNotEqual(trace[1][1], FIRST)

    async def test_both_candidates_unsorted_and_equal_times(self):
        before = view()
        saved = deepcopy(before)

        def reordered(request):
            new = view(request, T+11)
            return replace(new, claims=new.claims[::-1], evidence=new.evidence[::-1])

        await self.verify(before, P.ENDED_MATCH, fresh=reordered)
        self.assertEqual(before, saved)
        await self.verify(view(outcome="not_executed"), P.NOT_EXECUTED_ABSENT, reply=absent,
                          fresh=lambda request: view(request, outcome="not_executed"))

    async def test_preconditions_prevent_observation(self):
        v = view()
        for bad in (None, replace(v, claims=(), evidence=()), replace(v, evidence=v.evidence[1:]),
                    replace(v, claims=v.claims[:1]), view(intent_id=OTHER), view(step="network"),
                    view(attempt_no=1), view(attempt_no=False), view(binding=replace(B, generation=OTHER)),
                    view(status="registered"), view(at=T+1_000_000), view(commit=T+3), view(commit=T+7),
                    view(executor=READER), view(executor=CHECK), view(outcome=None),
                    replace(v, container_id=BOX+"x"), replace(v, start=replace(v.start, stop_intent_id=OTHER)),
                    replace(v, start=replace(v.start, visible=v.start.record)), object.__new__(pr.ProvisionView)):
            await self.verify(bad, calls=0)
        await self.verify(v, calls=0, deadline=True)

    async def test_invalid_assembly_never_reads(self):
        reads = []

        async def source(data):
            reads.append(data)

        class Derived(rt.ReadOnlyRangeRuntime):
            pass

        for adapter, reread in ((Derived(source), source), (rt.ReadOnlyRangeRuntime(source), None)):
            recovery = pr.ProvisionRecovery(adapter, reread)
            with patch.object(rt, "time") as clock:
                clock.monotonic_ns.return_value = 10
                self.assertIs(await recovery.check(origin(), BOX, view(), LIMIT_NS), P.PENDING)
        self.assertEqual(reads, [])

    async def test_uuid_exactness_before_each_read(self):
        class Child(int):
            pass

        class Derived(UUID):
            pass

        for bad in (UUID(int=True), UUID(int=Child(1)), UUID(int=0), Derived(int=1)):
            binding = replace(B, generation=bad)
            with self.subTest(source="expected", bad=bad), patch.object(rt, "time") as clock:
                clock.monotonic_ns.return_value = 10
                read = unittest.mock.AsyncMock(return_value=None)
                self.assertIs(await rt.ReadOnlyRangeRuntime(read).observe(binding, BOX, LIMIT_NS), rt.Observation.PENDING)
                read.assert_not_called()
            with self.subTest(source="generated", bad=bad), patch.object(rt, "uuid4", return_value=bad):
                await self.verify(view(), calls=0)
            with self.subTest(source="binding", bad=bad):
                await self.verify(view(), calls=1, reply=lambda q: replace(present(q), binding=binding))
            with self.subTest(source="reply", bad=bad), patch.object(rt, "uuid4", return_value=UUID(int=1)):
                await self.verify(view(), calls=1, reply=lambda q: replace(present(q), request_id=bad))

    async def test_observation_without_candidate_never_rereads(self):
        for reply in (absent, lambda q: None, lambda q: replace(present(q), request_id=FIRST),
                      lambda q: replace(present(q), binding=replace(B, generation=OTHER))):
            await self.verify(view(), calls=1, reply=reply)
        await self.verify(view(outcome="not_executed"), calls=1)
        await self.verify(view(), calls=0, deadline=9)

    async def test_new_read_required_even_when_times_equal(self):
        old = view()
        for stale in (lambda r: old, lambda r: view(FIRST), lambda r: replace(view(r), start=old.start),
                      lambda r: replace(view(r), start=replace(view(r).start, visible=old.start.record)),
                      lambda r: replace(view(r), start=replace(view(r).start, record=old.start.visible))):
            await self.verify(old, fresh=stale)
        with patch.object(pr, "uuid4", return_value=FIRST):
            await self.verify(old, calls=1)

    async def test_wait_drift_invalidates_candidate(self):
        def truncated(request):
            v = view(request)
            return replace(v, claims=v.claims[:1], evidence=v.evidence[1:])

        for fresh in (truncated, lambda r: None, lambda r: view(r, T+9), lambda r: view(r, T+1_000_000),
                      lambda r: view(r, tx=OTHER), lambda r: view(r, executor=OTHER),
                      lambda r: view(r, outcome="not_executed"), lambda r: replace(view(r), container_id="other"),
                      lambda r: replace(view(r), start=replace(view(r).start, stop_intent_id=OTHER)),
                      lambda r: replace(view(r), start=replace(view(r).start, reader=OTHER))):
            await self.verify(view(), fresh=fresh)
        await self.verify(view(), P.ENDED_MATCH, fresh=lambda r: view(r, T+999_999))

    async def test_remaining_observation_budget(self):
        await self.verify(view(), calls=1, times=(LIMIT_NS,))
        for times in ((12, LIMIT_NS), (12, 11), (12, True)):
            await self.verify(view(), times=times)

    async def test_private_failures_and_cancellation(self):
        def cancel(_):
            raise asyncio.CancelledError

        def fail(_):
            raise RuntimeError(BOX)

        for source in ("reply", "fresh"):
            with self.assertRaises(asyncio.CancelledError):
                await self.verify(view(), **{source: cancel})
        self.assertNotIn(BOX, repr(view()))
        with self.assertRaises(FrozenInstanceError):
            view().as_of = 0
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            await self.verify(view(), calls=1, reply=fail)
            await self.verify(view(), fresh=fail)
        self.assertEqual(output.getvalue(), "")
