"""§3.10.13: retain only the first lawful stop, regardless of subsequent observations."""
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
    from cyberlab.sandbox_manager import restart_evidence as restart
    from cyberlab.sandbox_manager.lease import LeaseLimits, LeaseOrigin, LeaseSnapshot
    from cyberlab.sandbox_manager.restart_evidence import RestartCheck as R, RestartOrigin, RestartRecord, RestartSnapshot
    from cyberlab.sandbox_manager.runtime import RuntimeBinding
    from cyberlab.sandbox_manager.stop_evidence import StopHistory, check_stop_evidence

GEN, STOP, TX, WRITER, READER, OTHER = (UUID(int=i) for i in range(1, 7))
ID, LATE = "0" * 26, 121_000_001
READY, RUNNING = ("ready", "provisioning"), ("running", "active")


def origin(pair=READY, gen=GEN):
    binding = RuntimeBinding("ses_"+ID, "sbn_"+ID, "range", "usr_"+ID, "scn_"+ID, 1, gen)
    return RestartOrigin(LeaseOrigin(binding, 0, LeaseLimits(120, 300, 50)), *pair, 1)


def sample(at=LATE, pair=READY, **changes):
    def row():
        return replace(RestartRecord(origin(pair), None, None, STOP, "admin", TX, 2), **changes)
    return RestartSnapshot(row(), row(), WRITER, READER, at)


def history(*rereads, pair=READY):
    return StopHistory((sample(3, pair),), rereads)


class StopTests(unittest.TestCase):
    def pending(self, current, evidence, now=LATE):
        self.assertIs(check_stop_evidence(origin(), current, evidence, now), R.PENDING)

    def test_late_double_expiry_and_repeated_readers(self):
        for pair in (READY, RUNNING):
            for reads in ((), (sample(3, pair), replace(sample(4, pair), reader=OTHER), sample(LATE, pair))):
                args = origin(pair), sample(LATE, pair), history(*reads, pair=pair), LATE
                before = deepcopy(args)
                for _ in range(2):
                    self.assertIs(check_stop_evidence(*args), R.STOP_RECORDED)
                self.assertEqual(args, before)

    def test_two_matching_late_views_cannot_overwrite_original(self):
        for changes in (dict(stop_reason="ttl"), dict(stop_intent_id=OTHER), dict(tx=OTHER),
                        dict(committed_at=3), dict(stop_reason="ttl", stop_intent_id=OTHER, tx=OTHER)):
            late = sample(**changes)
            self.assertIs(restart.check_restart(origin(), late, LATE), R.STOP_RECORDED)
            self.pending(late, history())
            self.pending(sample(), history(sample(4), late, sample()))
            self.pending(sample(), StopHistory((sample(3, **changes),), ()))
        self.pending(replace(sample(), writer=OTHER), history())
        self.pending(sample(), history(replace(sample(5), writer=OTHER)))

    def test_exactly_one_commit(self):
        for commits in ((), (sample(3), sample(3)), (sample(3), sample(4, tx=OTHER)),
                        (sample(3), sample(4, stop_reason="heartbeat"))):
            self.pending(sample(), StopHistory(commits, ()))
        self.pending(sample(), None)
        self.pending(None, history())

    def test_time_order_and_freshness(self):
        self.assertIs(check_stop_evidence(origin(), sample(3), history(sample(3)), 3), R.STOP_RECORDED)
        self.pending(sample(), StopHistory((sample(1),), ()))
        self.pending(sample(), history(sample(2)))
        self.pending(sample(), history(sample(5), sample(4)))
        self.pending(sample(), history(sample(LATE+1)))
        self.pending(sample(), history(), LATE+1)

    def test_cross_generation_and_untrusted_visibility(self):
        for bad in (sample(original=origin(gen=OTHER)), sample(original=origin(RUNNING)),
                    replace(sample(), reader=WRITER), replace(sample(), visible=sample(tx=OTHER).visible),
                    sample(stop_reason=None), sample(stop_intent_id=None)):
            self.pending(sample(), StopHistory((bad,), ()))
            self.pending(sample(), history(bad))
            self.pending(bad, history())

    def test_aliases_even_across_non_adjacent_reads(self):
        first, middle, current = sample(3), sample(4), sample()
        self.pending(replace(current, visible=current.record), history())
        for shared in (first.record, first.visible, middle.record, middle.visible):
            for side in ("record", "visible"):
                evidence = StopHistory((first,), (middle, sample(5)))
                self.pending(replace(current, **{side: shared}), evidence)
        self.pending(current, history(middle, sample(4), middle))

    def test_active_projection_never_recalculates_lease(self):
        lease = LeaseSnapshot(origin().lease.binding, "ready", 0, None, 120_000_000, origin().lease.created)
        active = sample(5, lease=lease, session_status="provisioning", stop_intent_id=None, stop_reason=None)
        with patch.object(restart, "check_lease", wraps=restart.check_lease) as calc:
            self.assertIs(restart.check_restart(origin(), active, 5), R.SAME_READY)
            calc.assert_called_once()
            calc.reset_mock()
            for bad in (active, replace(sample(5), visible=active.visible), sample(5, session_status="active")):
                self.pending(sample(), StopHistory((bad,), ()))
                self.pending(sample(), history(bad))
                self.pending(bad, history(), 5)
            calc.assert_not_called()

    def test_malformed_types_and_missing_fields(self):
        class Derived(tuple):
            pass

        class Reason(str):
            pass

        class DerivedHistory(StopHistory):
            pass

        for bad in (StopHistory([sample(3)], ()), StopHistory((sample(3),), Derived()),
                    DerivedHistory((sample(3),), ()), history(object()), history(True),
                    history(sample(4.0)), history(sample(stop_reason=Reason("admin"))),
                    history(sample(committed_at=2.0)), history(sample(tx=UUID(int=0))),
                    history(replace(sample(), record=None)), history(object.__new__(RestartSnapshot))):
            self.pending(sample(), bad)
        self.pending(sample(), history(), float(LATE))
        same_time = StopHistory((sample(1, committed_at=1),), ())
        self.assertIs(check_stop_evidence(origin(), sample(1, committed_at=1), same_time, 1), R.STOP_RECORDED)
        self.pending(sample(1, committed_at=1), same_time, True)
        self.pending(sample(1, committed_at=True), same_time, 1)

    def test_validate_before_comparing_untrusted_values(self):
        compared = []

        class Hostile:
            def __eq__(self, other):
                compared.append(other)
                raise RuntimeError("synthetic-private")

        for bad in (sample(stop_reason=Hostile()), sample(original=Hostile()), sample(tx=Hostile()),
                    sample(Hostile()), replace(sample(), writer=Hostile())):
            self.pending(sample(), history(bad))
        self.assertEqual(compared, [])

    def test_private_evidence_no_output_or_mutation(self):
        marker = "synthetic-private"
        evidence = history(sample(stop_reason=marker))
        self.assertNotIn(marker, repr(evidence))
        self.assertFalse(hasattr(evidence, "__dict__"))
        with self.assertRaises(FrozenInstanceError):
            evidence.commits = ()
        out = io.StringIO()
        with redirect_stdout(out), redirect_stderr(out), self.assertNoLogs():
            self.pending(sample(), evidence)
            self.pending(sample(), history(object.__new__(RestartSnapshot)))
            self.assertIs(check_stop_evidence(origin(), sample(), history(), LATE), R.STOP_RECORDED)
        self.assertEqual(out.getvalue(), "")
