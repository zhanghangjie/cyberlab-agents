"""§3.10.12: compare original renewals with independent lock-time snapshots."""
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
    from cyberlab.sandbox_manager import renewal_chain as chain_module
    from cyberlab.sandbox_manager.lease import LeaseCheck, LeaseLimits, LeaseOrigin, LeaseSnapshot, check_lease
    from cyberlab.sandbox_manager.renewal_chain import RenewalBase, RenewalEvidence, RenewalHistory, check_renewal_chain
    from cyberlab.sandbox_manager.renewal_replay import (
        RenewedEvent, RenewalCheck, RenewalCommit, RenewalRecord, RenewalView, verify_renewal_replay,
    )
    from cyberlab.sandbox_manager.restart_evidence import (
        RestartCheck as R, RestartOrigin, RestartRecord, RestartSnapshot, check_restart,
    )
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ID, S = "0"*26, 1_000_000
GEN, BASE, CALLER, WRITER, READER, OTHER = (UUID(int=i) for i in range(1, 7))
READY, RUNNING = ("ready", "provisioning"), ("running", "active")
ONE = dict(i=1, previous=10, decision=50, committed=65)
TWO = dict(i=2, previous=50, decision=80, committed=81)
THREE = dict(i=3, previous=80, decision=110, committed=111)


def origin(gen=GEN):
    binding = RuntimeBinding("ses_"+ID, "sbn_"+ID, "range", "usr_"+ID, "scn_"+ID, 1, gen)
    return LeaseOrigin(binding, 0, LeaseLimits(120, 300, 50))


def lease(activity, pair=READY, gen=GEN):
    return LeaseSnapshot(origin(gen).binding, pair[0], 0, activity*S, (activity+120)*S, LeaseLimits(120, 300, 50))


def planned(i, previous, decision, pair=READY, gen=GEN, intent=None, ref=None, event_id=None, seq=None, **meta):
    event = RenewedEvent(event_id or "evt_"+str(i)*26, seq or i*5, "sandbox.renewed", "sandbox", "sbn_"+ID,
                         "ses_"+ID, None, "student", decision*S, "sbn_"+ID, (decision+120)*S)
    return RenewalRecord(origin(gen), intent or UUID(int=10+i), "renew", CALLER, ref or UUID(int=20+i),
                         decision*S, lease(previous, pair, gen), decision*S, LeaseLimits(120, 300, 50),
                         1, 20, lease(decision, pair, gen), (event,))


def evidence(i, committed, tx=None, **facts):
    key = tx or UUID(int=30+i)
    commit = RenewalCommit(planned(i, **facts), key, key, key, WRITER, committed*S)
    visible = RenewalView(planned(i, **facts), key, READER, committed*S)
    return RenewalEvidence((commit,), visible)


def history(*rows, pair=READY, gen=GEN):
    base = RenewalBase(lease(10, pair, gen), BASE, 11*S)
    return RenewalHistory(base, tuple(planned(pair=pair, gen=gen, **r) for r in rows),
                          tuple(evidence(pair=pair, gen=gen, **r) for r in rows))


def original(pair=READY):
    return RestartOrigin(origin(), *pair, S)


def snapshot(at, pair=READY, activity=80, committed=81, tx=UUID(int=32), writer=WRITER, stop=False):
    def row():
        if stop:
            return RestartRecord(original(pair), None, None, OTHER, "admin", UUID(int=41), 82*S)
        return RestartRecord(original(pair), lease(activity, pair), pair[1], None, None, tx, committed*S)

    return RestartSnapshot(row(), row(), writer, READER, at)


class ChainTests(unittest.TestCase):
    def linked(self, chain, expected=R.PENDING, at=90*S, pair=READY, **changes):
        # Isolate association failures from malformed individual records.
        current = snapshot(at, pair, **changes)
        self.assertIsNot(check_restart(original(pair), current, at), R.PENDING)
        for row, proof in zip(chain.planned, chain.entries, strict=True):
            self.assertIs(verify_renewal_replay(row, proof.commits, proof.visible, at), RenewalCheck.RECORDED)
        self.assertIs(check_renewal_chain(original(pair), current, chain, at), expected)

    def test_old_timeout_then_one_or_two_renewals(self):
        for pair, same in ((READY, R.SAME_READY), (RUNNING, R.SAME_RUNNING)):
            stale = check_lease(origin(), lease(10, pair), 60*S+1, "reconcile", None)
            self.assertIs(stale, LeaseCheck.HEARTBEAT)
            self.linked(history(ONE, pair=pair), same, pair=pair, activity=50, committed=65, tx=UUID(int=31))
            chain = history(ONE, TWO, pair=pair)
            for at, result in ((130*S, same), (130*S+1, R.HEARTBEAT), (200*S, R.HEARTBEAT), (200*S+1, R.TTL)):
                self.linked(chain, result, at, pair)

    def test_current_projection_must_be_the_final_commit(self):
        chain = history(ONE, TWO)
        for changes in (dict(activity=50), dict(tx=OTHER), dict(writer=OTHER), dict(committed=82)):
            self.linked(chain, **changes)
        self.linked(history(ONE, TWO, gen=OTHER))
        self.linked(history(ONE, TWO, pair=RUNNING))

    def test_independent_base_and_time_order(self):
        chain = history(ONE, TWO)
        for change in (dict(lease=lease(9)), dict(lease=replace(lease(10), ready_at=False)),
                       dict(committed_at=10*S-1), dict(committed_at=50*S+1), dict(tx=UUID(int=31))):
            self.linked(replace(chain, base=replace(chain.base, **change)))
        self.linked(history(ONE | dict(committed=81), TWO))
        self.linked(history(ONE, TWO | dict(previous=49)))

    def test_middle_omission_and_reversed_order(self):
        self.linked(history(ONE, TWO, THREE), R.SAME_READY, 120*S, activity=110, committed=111, tx=UUID(int=33))
        for rows in ((ONE, THREE), (TWO, ONE, THREE), (ONE, TWO, TWO, THREE)):
            self.linked(history(*rows), at=120*S, activity=110, committed=111, tx=UUID(int=33))

    def test_reused_identifiers_and_non_increasing_event_sequence(self):
        for change in (dict(intent=UUID(int=12)), dict(ref=UUID(int=22)), dict(tx=UUID(int=32)),
                       dict(event_id="evt_"+"2"*26), dict(seq=10), dict(seq=11)):
            self.linked(history(ONE | change, TWO))
        a = ONE | dict(committed=50)
        b = TWO | dict(decision=50, committed=50)
        self.linked(history(a, b), R.SAME_READY, 50*S, activity=50, committed=50)
        c = THREE | dict(previous=50, decision=50, committed=50)
        d = c | dict(i=4)
        self.linked(history(a, b, c, d), R.SAME_READY, 50*S, activity=50, committed=50, tx=UUID(int=34))
        self.linked(history(a, c, b, d), at=50*S, activity=50, committed=50, tx=UUID(int=34))

    def test_stale_lock_projection_can_report_an_unwarranted_timeout(self):
        chain = history(ONE, TWO)
        stale = snapshot(110*S, activity=50, committed=65, tx=UUID(int=31))
        self.assertIs(check_restart(original(), stale, 110*S), R.HEARTBEAT)
        self.assertIs(check_renewal_chain(original(), stale, chain, 110*S), R.PENDING)
        self.linked(chain, R.SAME_READY, 110*S)

    def test_early_stop_and_unknown_view_do_not_consult_history(self):
        at = 300*S
        with patch.object(chain_module, "verify_renewal_replay", wraps=verify_renewal_replay) as replay:
            for chain in (None, history(ONE, TWO)):
                self.assertIs(check_renewal_chain(original(), snapshot(at, stop=True), chain, at), R.STOP_RECORDED)
                self.assertIs(check_renewal_chain(original(), None, chain, at), R.PENDING)
            replay.assert_not_called()
            current = snapshot(90*S, activity=50, committed=65, tx=UUID(int=31))
            self.assertIs(check_renewal_chain(original(), current, history(ONE), 90*S), R.SAME_READY)
            replay.assert_called_once()

    def test_invalid_input_and_hidden_failures(self):
        chain = history(ONE, TWO)
        current = snapshot(90*S)
        for bad in (None, object.__new__(RenewalHistory), replace(chain, planned=(), entries=()),
                    replace(chain, planned=list(chain.planned)), replace(chain, entries=chain.entries[1:]),
                    replace(chain, base=replace(chain.base, committed_at=float(11*S))),
                    replace(chain, entries=chain.entries[::-1]), replace(chain, base=replace(chain.base, tx=UUID(int=0))),
                    replace(chain, entries=(replace(chain.entries[0], visible=None), chain.entries[1]))):
            self.assertIs(check_renewal_chain(original(), current, bad, 90*S), R.PENDING)

    def test_immutable_silent_and_repeated(self):
        chain, current = history(ONE, TWO), snapshot(90*S)
        saved = deepcopy((chain, current))
        for obj, field in ((chain, "base"), (chain.base, "tx"), (chain.entries[0], "commits")):
            self.assertNotIn(field, repr(obj))
            self.assertFalse(hasattr(obj, "__dict__"))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            for _ in range(2):
                self.assertIs(check_renewal_chain(original(), current, chain, 90*S), R.SAME_READY)
            invalid = replace(chain, base=replace(chain.base, tx="synthetic-private"))
            self.assertIs(check_renewal_chain(original(), current, invalid, 90*S), R.PENDING)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual((chain, current), saved)
