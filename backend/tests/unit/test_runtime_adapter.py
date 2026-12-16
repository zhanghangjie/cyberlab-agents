"""§3.10.2 synthetic observations with the real read-only adapter."""
import asyncio
import io
import sys
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import FrozenInstanceError, fields, replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager import runtime as rt

ULID = "7" + "Z" * 25
B = rt.RuntimeBinding("ses_" + ULID, "sbn_" + ULID, "range", "usr_" + ULID, "scn_" + ULID, 1, uuid4())
O = rt.Observation
BOX = "synthetic-private-resource"


def observe(reader, binding=B, box=BOX, deadline=None):
    limit = time.monotonic_ns() + 2_000_000_000 if deadline is None else deadline
    return rt.ReadOnlyRangeRuntime(reader).observe(binding, box, limit)


def sample(q):
    return rt.ObservationSample(q.request_id, q.container_id, time.monotonic_ns(), "present", B)


class Derived(str):
    pass


class ObservationTests(unittest.IsolatedAsyncioTestCase):
    async def test_independent_binding(self):
        async def read(q):
            return replace(sample(q), binding=actual)
        actual = replace(B)
        self.assertIs(await observe(read), O.MATCH)
        for field in fields(B):
            value = getattr(B, field.name)
            updated = {"generation": uuid4(), "scenario_version": 2147483647,
                       "sandbox_kind": "code_exec"}.get(field.name)
            actual = replace(B, **{field.name: updated or value[:-1] + "A"})
            self.assertIs(await observe(read), O.CONFLICT)
        actual = replace(B, sandbox_kind="code_exec")
        self.assertIs(await observe(read, actual), O.MATCH)

    async def test_code_exec_absence_and_replayed_reply(self):
        binding = replace(B, sandbox_kind="code_exec")
        replies = []

        async def read(q):
            replies.append(rt.ObservationSample(q.request_id, q.container_id, 10, "absent", None))
            return replies[0]

        adapter = rt.ReadOnlyRangeRuntime(read)
        # Both time windows admit the first sample. Only its request ID is stale.
        with patch.object(rt, "time") as clock:
            clock.monotonic_ns.return_value = 10
            self.assertIs(await adapter.observe(binding, BOX, 10**9), O.ABSENT)
            self.assertIs(await adapter.observe(binding, BOX, 10**9), O.PENDING)
        self.assertEqual(len(replies), 2)
        self.assertNotEqual(replies[0].request_id, replies[1].request_id)

    async def test_bad_binding_never_conflicts_or_starts_read(self):
        calls = []
        async def read(q):
            calls.append(q)
            return replace(sample(q), binding=bad)
        for bad in (None, {}, replace(B, generation=UUID(int=0)), replace(B, generation=str(B.generation)),
                    replace(B, scenario_version=True), replace(B, scenario_version=0),
                    replace(B, scenario_version=2147483648), replace(B, sandbox_kind=Derived("range")),
                    replace(B, session_id="ses_8" + "A"*25), replace(B, sandbox_id=B.session_id),
                    replace(B, student_id=B.student_id.lower()), replace(B, scenario_id="scn_" + "I"*26)):
            self.assertIs(await observe(read, bad), O.PENDING)
            self.assertFalse(calls)
            self.assertIs(await observe(read), O.PENDING)
            self.assertEqual(len(calls), 1)
            calls.clear()
        for value in (None, "", "x y", "\tx", "x\0", "x\u200b", Derived(BOX)):
            self.assertIs(await observe(read, box=value), O.PENDING)
        for limit in (True, -1, 0, float("inf"), time.monotonic_ns()):
            self.assertIs(await observe(read, deadline=limit), O.PENDING)
        self.assertFalse(calls)
        self.assertIs(await observe(None), O.PENDING)

    async def test_exact_evidence(self):
        async def read(q):
            return replace(sample(q), **changes)
        changes = dict(finding="absent", binding=None)
        self.assertIs(await observe(read), O.ABSENT)
        for changes in (dict(finding="absent"), dict(finding="unknown"), dict(binding=None),
                        dict(finding=Derived("present")), dict(request_id=uuid4()), dict(container_id=BOX[:-1]),
                        dict(container_id=Derived(BOX)), dict(observed_ns=True), dict(observed_ns=0),
                        dict(observed_ns=time.monotonic_ns()+10_000_000_000)):
            self.assertIs(await observe(read), O.PENDING)
        for missing in (None, {}, object()):
            async def incomplete(q):
                return missing
            self.assertIs(await observe(incomplete), O.PENDING)

    async def test_window(self):
        async def read(q):
            return replace(sample(q), observed_ns=stamp)
        for stamp, checked, expected in ((10, 10, O.MATCH), (11, 11, O.MATCH), (11, 10, O.PENDING),
                                         (9, 10, O.PENDING), (10, 9, O.PENDING), (10, 10**9, O.PENDING)):
            with patch.object(rt, "time") as clock:
                clock.monotonic_ns.side_effect = [10, checked]
                self.assertIs(await observe(read, deadline=10**9), expected)

    async def test_crossed_replies(self):
        calls = []
        ready = asyncio.Event()
        async def read(q):
            calls.append(q)
            if len(calls) == 2:
                ready.set()
            await ready.wait()
            return sample(calls[1] if q is calls[0] else calls[0])
        self.assertEqual(await asyncio.gather(observe(read), observe(read)), [O.PENDING]*2)
        self.assertEqual(len(calls), 2)
        self.assertNotEqual(calls[0].request_id, calls[1].request_id)
        for q in calls:
            self.assertEqual(q.request_id.version, 4)
            self.assertEqual([f.name for f in fields(q)], ["request_id", "container_id"])
            self.assertNotIn(BOX, repr(q) + repr(sample(q)))
            with self.assertRaises(FrozenInstanceError):
                q.container_id = "other"

    async def test_timeout_and_cancellation(self):
        entered = asyncio.Event()
        async def wait(q):
            entered.set()
            await asyncio.Event().wait()
        self.assertIs(await asyncio.wait_for(observe(wait, deadline=time.monotonic_ns()+50_000_000), 1), O.PENDING)
        self.assertTrue(entered.is_set())
        entered.clear()
        task = asyncio.create_task(observe(wait))
        await asyncio.wait_for(entered.wait(), 1)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task

    async def test_private_failure(self):
        async def fail(q):
            raise RuntimeError(BOX)
        stream = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stderr(stream), redirect_stdout(stream):
            self.assertIs(await observe(fail), O.PENDING)
        self.assertEqual(stream.getvalue(), "")

    async def test_caller_cancel_survives_reader_cleanup(self):
        for fails in (False, True):
            entered = asyncio.Event()
            calls = []

            async def read(q):
                calls.append(q)
                entered.set()
                try:
                    await asyncio.Event().wait()
                except asyncio.CancelledError:
                    if fails:
                        raise RuntimeError(BOX)
                    return sample(q)

            task = asyncio.create_task(observe(read))
            await asyncio.wait_for(entered.wait(), 1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError) as caught:
                await task
            self.assertIsNone(caught.exception.__context__)
            self.assertEqual(caught.exception.args, ())
            self.assertEqual((len(calls), task.cancelling()), (1, 1))

    async def test_existing_cancel_count_and_internal_timeout(self):
        async def read(q):
            return sample(q)

        async def late(q):
            try:
                await asyncio.Event().wait()
            except asyncio.CancelledError:
                return sample(q)

        async def worker():
            task = asyncio.current_task()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.sleep(0)
            self.assertEqual(task.cancelling(), 1)
            self.assertIs(await observe(read), O.MATCH)
            self.assertIs(await observe(late, deadline=time.monotonic_ns()+50_000_000), O.PENDING)
            self.assertEqual(task.cancelling(), 1)

        await asyncio.wait_for(asyncio.create_task(worker()), 1)

    async def test_pending_and_reader_cancellation_are_private(self):
        calls = []

        async def read(q):
            calls.append(q)
            try:
                await asyncio.sleep(0)
            except asyncio.CancelledError:
                if pending:
                    return sample(q)
                raise asyncio.CancelledError(BOX) from RuntimeError(BOX)

        async def worker():
            task = asyncio.current_task()
            if pending:
                task.cancel(BOX)
            else:
                asyncio.get_running_loop().call_soon(task.cancel)
            with self.assertRaises(asyncio.CancelledError) as caught:
                await observe(read)
            self.assertEqual(caught.exception.args, ())
            self.assertIsNone(caught.exception.__cause__)
            self.assertIsNone(caught.exception.__context__)
            self.assertEqual(task.cancelling(), 1)

        for pending in (True, False):
            await asyncio.create_task(worker())
            self.assertEqual(len(calls), 0 if pending else 1)

    async def test_cancel_checkpoint_preserves_original_window(self):
        calls = []

        async def read(q):
            calls.append(q)

        async def worker():
            task = asyncio.current_task()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.sleep(0)
            for resumed in (9, 10**9):
                with patch.object(rt, "time") as clock:
                    clock.monotonic_ns.side_effect = (10, resumed, resumed)
                    self.assertIs(await observe(read, deadline=10**9), O.PENDING)
            self.assertEqual((calls, task.cancelling()), ([], 1))

            async def stale(q):
                return rt.ObservationSample(q.request_id, BOX, 14, "present", B)

            for checked in (15, 21):
                with self.subTest(checked=checked), patch.object(rt, "time") as clock:
                    clock.monotonic_ns.side_effect = (10, 20, checked)
                    self.assertIs(await observe(stale, deadline=10**9), O.PENDING)

        await asyncio.create_task(worker())

    async def test_same_adapter_overlapping_observations(self):
        for mode in ("cross", "stale", "deadline"):
            with self.subTest(mode=mode), patch.object(rt, "time") as clock:
                start = 10
                early = start + 2_000_000_000
                clock.monotonic_ns.return_value = start
                calls = []
                ready = asyncio.Event()
                replies = {}

                async def read(query):
                    name = asyncio.current_task().get_name()
                    calls.append((name, query.request_id))
                    stamp = start - 1 if mode == "stale" and name == "first" else start
                    replies[name] = replace(sample(query), observed_ns=stamp)
                    if len(replies) == 2:
                        # Both calls have started. Only the first deadline expires.
                        if mode == "deadline":
                            clock.monotonic_ns.return_value = early
                        ready.set()
                    await ready.wait()
                    if mode == "cross":
                        return replies["second" if name == "first" else "first"]
                    return replies[name]

                adapter = rt.ReadOnlyRangeRuntime(read)
                first = asyncio.create_task(adapter.observe(B, BOX, early), name="first")
                second = asyncio.create_task(adapter.observe(B, BOX, early + 10**9), name="second")
                results = await asyncio.wait_for(asyncio.gather(first, second), 1)
                self.assertCountEqual([name for name, _ in calls], ["first", "second"])
                self.assertEqual(len({request for _, request in calls}), 2)
                self.assertEqual(results, [O.PENDING, O.PENDING if mode == "cross" else O.MATCH])
