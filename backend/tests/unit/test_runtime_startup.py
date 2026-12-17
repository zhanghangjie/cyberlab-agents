"""§3.10.8. Synthetic startup deadlines and replay of independently visible commits."""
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
    from cyberlab.sandbox_manager.runtime import RuntimeBinding
    from cyberlab.sandbox_manager.startup import StartCheck, StartOrigin, StartRecord, StartSnapshot, check_start

ZERO, GEN, INTENT, CALLER, REF, TX, WRITER, READER, OTHER = (UUID(int=i) for i in range(9))
ID = "0" * 26
D = 120_000_001
TIMEOUT = "SANDBOX_START_TIMEOUT"


def origin():
    binding = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)
    return StartOrigin(binding, INTENT, "provision", CALLER, REF, 1, 120)


def snapshot(observed=D+4, original=None, **overrides):
    def entry():
        row = StartRecord(replace(origin(), **(original or {})), "completed", "ready", "ready", D-1, D+2, TX)
        return replace(row, **overrides)

    return StartSnapshot(entry(), entry(), WRITER, READER, observed, None)


def unfinished(at, status="registered", committed=1):
    return snapshot(at, status=status, state="provisioning", result=None, decided_at=None, committed_at=committed)


class Text(str):
    pass


class StartupTests(unittest.TestCase):
    def pending(self, sample, at=D+4, expected=None):
        self.assertIs(check_start(origin() if expected is None else expected, sample, at), StartCheck.PENDING)

    def test_restarts_do_not_move_the_original_deadline(self):
        for status, commit in (("registered", 1), ("claimed", D-1)):
            for at in (D-1, D, D+1, 10**12):
                sample = unfinished(at, status, commit)
                result = StartCheck.WAITING if at < D else StartCheck.TIMED_OUT
                self.assertIs(check_start(origin(), sample, at), result)
                self.pending(sample, at+1)  # unfinished requires a fresh locked view

    def test_creation_snapshot_extremes_and_equal_times(self):
        for seconds in (1, 600):
            values = dict(registered_at=0, start_timeout_seconds=seconds)
            expected = replace(origin(), **values)
            at = seconds * 1_000_000
            ready = snapshot(0, original=values, decided_at=0, committed_at=0)
            self.assertIs(check_start(expected, ready, 0), StartCheck.READY_RECORDED)
            timeout = snapshot(at, original=values, decided_at=at, committed_at=at, state="failed", result=TIMEOUT)
            self.assertIs(check_start(expected, timeout, at), StartCheck.TIMEOUT_RECORDED)
            self.pending(snapshot(at, original=values, decided_at=at, committed_at=at), at, expected)

    def test_original_lock_decision_controls_late_commit_and_read(self):
        for commit, seen in ((D-1, D-1), (D-1, D+1), (D+2, D+4)):
            sample = snapshot(seen, committed_at=commit)
            for now in (seen, D+4, 10**12):
                self.assertIs(check_start(origin(), sample, now), StartCheck.READY_RECORDED)
        for locked in (D-1, D, D+1):
            timed = snapshot(state="failed", result=TIMEOUT, decided_at=locked)
            if locked < D:
                self.pending(timed)
            else:
                self.assertIs(check_start(origin(), timed, D+4), StartCheck.TIMEOUT_RECORDED)
                self.pending(snapshot(decided_at=locked))

    def test_replay_requires_every_original_field(self):
        base = origin()
        for drift in (dict(intent_id=OTHER), dict(caller=OTHER), dict(request_ref=OTHER),
                      dict(registered_at=2), dict(start_timeout_seconds=121),
                      dict(binding=replace(base.binding, generation=OTHER)),
                      dict(binding=replace(base.binding, scenario_version=2))):
            self.pending(snapshot(original=drift))
            self.pending(snapshot(), expected=replace(base, **drift))
        for bad in (dict(operation="renew"), dict(intent_id=ZERO), dict(registered_at=-1),
                    dict(start_timeout_seconds=0), dict(start_timeout_seconds=601),
                    dict(binding=replace(base.binding, sandbox_kind="code_exec"))):
            self.pending(snapshot(original=bad), expected=replace(base, **bad))

    def test_independent_matching_commit_without_stop(self):
        sample = snapshot()
        for change in (dict(writer=READER), dict(reader=ZERO), dict(writer=ZERO), dict(stop_intent_id=OTHER),
                       dict(stop_intent_id=False), dict(observed_at=D+1), dict(observed_at=D+5)):
            self.pending(replace(sample, **change))
        self.pending(replace(unfinished(D+4), stop_intent_id=OTHER))
        for field in ("record", "visible"):
            for row in (None, snapshot(tx=OTHER).record, snapshot(committed_at=D+1).record,
                        snapshot(decided_at=D-2).record, snapshot(original=dict(intent_id=OTHER)).record):
                self.pending(replace(sample, **{field: row}))

    def test_order_and_result_combinations(self):
        for invalid in (dict(decided_at=0), dict(decided_at=None), dict(tx=ZERO), dict(committed_at=D-2),
                        dict(state="running"), dict(status="claimed"), dict(result=TIMEOUT),
                        dict(state="failed", result="SANDBOX_START_FAILED", decided_at=D)):
            self.pending(snapshot(**invalid))
        self.pending(unfinished(D+4, committed=0))
        for status in ("unknown", "invalidated", "completed"):
            self.pending(unfinished(D+4, status))
        fresh = dict(status="registered", result=None, decided_at=None, state="provisioning")
        for extra in (dict(result="ready"), dict(decided_at=D), dict(state="ready")):
            self.pending(snapshot(**(fresh | extra)))

    def test_exact_types_before_equality(self):
        sample = snapshot()
        for change in (dict(registered_at=True), dict(start_timeout_seconds=120.0),
                       dict(operation=Text("provision")), dict(binding=replace(origin().binding, scenario_version=True))):
            self.pending(sample, expected=replace(origin(), **change))
            self.pending(snapshot(original=change))
        for field in ("record", "visible"):
            for change in (dict(result=Text("ready")), dict(state=Text("ready")), dict(status=Text("completed")),
                           dict(committed_at=float(D+2)), dict(decided_at=float(D-1))):
                self.pending(replace(sample, **{field: snapshot(**change).record}))
        self.pending(replace(sample, observed_at=float(D+4)))
        self.pending(sample, float(D+4))
        self.pending(unfinished(1), True)

    def test_private_immutable_results_and_unknown_commit(self):
        sample, expected = snapshot(), origin()
        before = deepcopy((sample, expected))
        for obj, field in ((expected, "binding"), (sample.record, "status"), (sample, "visible")):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(field, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(None, 10**12)
            self.pending(object.__new__(StartSnapshot))
            self.pending(replace(sample, visible=object.__new__(StartRecord)))
            self.pending(sample, expected=object.__new__(StartOrigin))
            self.pending(snapshot(result="synthetic-private"))
            self.assertIs(check_start(expected, sample, D+4), StartCheck.READY_RECORDED)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual((sample, expected), before)
        self.assertEqual({x.value for x in StartCheck},
                         {"pending", "waiting", "timed_out", "ready_recorded", "timeout_recorded"})
