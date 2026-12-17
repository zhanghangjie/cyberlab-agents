"""§3.10.10: synthetic range restarts, independent histories and lock-time projections."""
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
    from cyberlab.sandbox_manager.lease import LeaseCheck, LeaseLimits, LeaseOrigin, LeaseSnapshot, check_lease
    from cyberlab.sandbox_manager.restart_evidence import (
        RestartCheck as R, RestartOrigin, RestartRecord, RestartSnapshot, check_restart,
    )
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, TX, WRITER, READER, STOP, OTHER = (UUID(int=i) for i in range(7))
ID, T0, S = "0" * 26, 1, 1_000_000
READY, RUNNING = ("ready", "provisioning"), ("running", "active")
PAIRS = ((READY, R.SAME_READY), (RUNNING, R.SAME_RUNNING))


def binding():
    return RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)


def original(pair=READY):
    return RestartOrigin(LeaseOrigin(binding(), T0, LeaseLimits(120, 300, 50)), *pair, T0+1)


def row(pair=READY, **changes):
    lease = LeaseSnapshot(binding(), pair[0], T0, None, T0+120*S, LeaseLimits(120, 300, 50))
    return replace(RestartRecord(original(pair), lease, pair[1], None, None, TX, T0+1), **changes)


def snapshot(at, pair=READY, **changes):
    return RestartSnapshot(row(pair, **changes), row(pair, **changes), WRITER, READER, at)


def stopped(at, pair=READY):
    return snapshot(at, pair, lease=None, session_status=None, stop_intent_id=STOP, stop_reason="admin")


class Text(str):
    pass


class RestartTests(unittest.TestCase):
    def pending(self, sample, at=20, pair=READY):
        self.assertIs(check_restart(original(pair), sample, at), R.PENDING)

    def test_renewal_committed_before_scan_lock(self):
        now = T0+50*S+1
        for pair, same in PAIRS:
            expected = original(pair)
            stale = row(pair).lease
            self.assertIs(check_lease(expected.lease, stale, now, "reconcile", None), LeaseCheck.HEARTBEAT)

            def renewed():
                current = LeaseSnapshot(binding(), pair[0], T0, T0+49*S, T0+169*S, LeaseLimits(100, 300, 60))
                return row(pair, lease=current, committed_at=T0+49*S+1)

            sample = RestartSnapshot(renewed(), renewed(), WRITER, READER, now)
            self.assertIs(check_restart(expected, sample, now), same)
            self.pending(replace(sample, visible=row(pair)), now, pair)
            late = replace(renewed(), committed_at=T0+49*S-1)
            self.pending(replace(sample, record=late, visible=replace(renewed(), committed_at=T0+49*S-1)), now, pair)

    def test_boundaries_and_repeated_restarts_preserve_state(self):
        for pair, same in PAIRS:
            for seconds, before, after in ((50, same, R.HEARTBEAT), (120, R.HEARTBEAT, R.TTL)):
                for delta in (-1, 0, 1):
                    at = T0+seconds*S+delta
                    expected, sample = original(pair), snapshot(at, pair)
                    saved = deepcopy((expected, sample))
                    for _ in range(2):
                        self.assertIs(check_restart(expected, sample, at), after if delta > 0 else before)
                    self.assertEqual((expected, sample), saved)

    def test_absolute_limit_while_heartbeat_still_valid(self):
        for pair, same in PAIRS:
            def capped():
                lease = LeaseSnapshot(binding(), pair[0], T0, T0+45*S, T0+60*S, LeaseLimits(60, 60, 31))
                return row(pair, lease=lease, committed_at=T0+45*S)

            for delta in (-1, 0, 1):
                at = T0+60*S+delta
                sample = RestartSnapshot(capped(), capped(), WRITER, READER, at)
                self.assertIs(check_restart(original(pair), sample, at), R.TTL if delta > 0 else same)

    def test_stop_survives_late_double_expiry(self):
        for pair, _ in PAIRS:
            for at in (T0+1, T0+121*S):
                sample = stopped(at, pair)
                self.assertIs(check_restart(original(pair), sample, at), R.STOP_RECORDED)
                for change in (dict(stop_reason="ttl"), dict(stop_intent_id=OTHER)):
                    self.pending(replace(sample, visible=replace(sample.visible, **change)), at, pair)
        for reason in (None, "", "two words", "admin\n", "a\0b", Text("admin"), False):
            self.pending(snapshot(20, lease=None, session_status=None, stop_intent_id=STOP, stop_reason=reason))
        self.pending(snapshot(20, stop_intent_id=STOP, stop_reason="admin"))
        self.pending(snapshot(20, lease=None, session_status=None, stop_reason="admin"))

    def test_crossed_states_missing_facts_and_false_visibility(self):
        for pair, other in ((READY, RUNNING), (RUNNING, READY)):
            self.pending(snapshot(20, pair, lease=row(other).lease, session_status=other[1]), pair=pair)
            self.pending(snapshot(20, pair, session_status=other[1]), pair=pair)
            self.pending(snapshot(20, pair, lease=None), pair=pair)
            self.pending(snapshot(20, pair, session_status=None), pair=pair)
        for bad in (("ready", "active"), ("running", "provisioning"), ("stopping", "active")):
            self.pending(stopped(20, bad), pair=bad)
        sample = snapshot(20)
        for change in (dict(reader=WRITER), dict(reader=ZERO), dict(visible=sample.record),
                       dict(visible=row(tx=OTHER)), dict(record=row(committed_at=3)), dict(observed_at=19)):
            self.pending(replace(sample, **change))
        for at in (T0, 21):
            self.pending(snapshot(20, committed_at=at))

    def test_nested_exact_types_and_binding_before_comparison(self):
        sample = snapshot(20)
        for change in (dict(ready_at=True), dict(ready_at=2), dict(state=Text("ready")),
                       dict(binding=replace(binding(), generation=OTHER)),
                       dict(binding=replace(binding(), generation=UUID(int=True))),
                       dict(effective=LeaseLimits(120.0, 300, 50)), dict(lease_expires_at=T0+120*S+1)):
            altered = replace(row().lease, **change)
            for field in ("record", "visible"):
                self.pending(replace(sample, **{field: row(lease=altered)}))
            self.pending(snapshot(20, lease=altered))
        self.pending(snapshot(20, session_status=Text("provisioning")))
        self.pending(snapshot(20.0), 20.0)
        self.pending(snapshot(20, committed_at=2.0))

    def test_stop_still_requires_valid_independent_origins(self):
        other_lease = replace(original().lease, binding=replace(binding(), generation=OTHER))
        self.assertIs(check_restart(replace(original(), lease=other_lease), stopped(20), 20), R.PENDING)
        for changes in (dict(ready_at=True), dict(ready_at=-1), dict(ready_at=3),
                        dict(created=LeaseLimits(120, 119, 50)), dict(created=LeaseLimits(120, 300, 30)),
                        dict(binding=replace(binding(), sandbox_kind="code_exec"))):
            def bad():
                return replace(original(), lease=replace(original().lease, **changes))

            sample = stopped(20)
            self.pending(replace(sample, visible=replace(sample.visible, original=bad())))
            agreed = replace(sample, record=replace(sample.record, original=bad()),
                             visible=replace(sample.visible, original=bad()))
            self.assertIs(check_restart(bad(), agreed, 20), R.PENDING)

    def test_immutable_and_private_on_unknown_inputs(self):
        sample = stopped(20)
        for obj, field in ((original(), "state"), (sample.record, "tx"), (sample, "writer")):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(field, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(None)
            self.pending(object.__new__(RestartSnapshot))
            self.pending(replace(sample, record=object.__new__(RestartRecord)))
            self.pending(snapshot(20, stop_reason="private-synthetic"))
            self.assertIs(check_restart(original(), sample, 20), R.STOP_RECORDED)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual({item.value for item in R},
                         {"pending", "stop_recorded", "same_ready", "same_running", "ttl", "heartbeat"})
