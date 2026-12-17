"""§3.10.11: independently built synthetic renewal histories, without replaying an action."""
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
    from cyberlab.sandbox_manager.lease import LeaseLimits, LeaseOrigin, LeaseSnapshot
    from cyberlab.sandbox_manager.renewal_replay import (
        RenewedEvent, RenewalCheck, RenewalCommit, RenewalRecord, RenewalView, verify_renewal_replay,
    )
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, INTENT, CALLER, REF, TX, WRITER, READER, OTHER = (UUID(int=i) for i in range(9))
T0, S, ID = 1, 1_000_000, "0" * 26
BOUND, COMMIT, SEEN = T0+70*S, T0+85*S, T0+230*S
OK, WAIT = RenewalCheck.RECORDED, RenewalCheck.PENDING


def record(state="ready", decision=BOUND, maximum=300, grace=80, expiry=None, event_changes=None, **changes):
    binding = RuntimeBinding("ses_"+ID, "sbn_"+ID, "range", "usr_"+ID, "scn_"+ID, 1, GEN)
    origin = LeaseOrigin(binding, T0, LeaseLimits(120, 300, 50))
    before = LeaseSnapshot(binding, state, T0, T0+20*S, T0+140*S, LeaseLimits(100, 300, 50))
    limits = LeaseLimits(80, maximum, grace)
    if expiry is None:
        expiry = decision+120*S
    after = LeaseSnapshot(binding, state, T0, decision, expiry, limits)
    event = RenewedEvent("evt_"+ID, 1, "sandbox.renewed", "sandbox", binding.sandbox_id, binding.session_id,
                         None, "student", decision+1, binding.sandbox_id, expiry)
    row = RenewalRecord(origin, INTENT, "renew", CALLER, REF, T0+21*S, before, decision, limits, 1, 20,
                        after, (replace(event, **(event_changes or {})),))
    return replace(row, **changes)


def history(tx=TX, committed_at=COMMIT, **changes):
    return dict(expected=record(**changes),
                commits=(RenewalCommit(record(**changes), tx, tx, tx, WRITER, committed_at),),
                visible=RenewalView(record(**changes), tx, READER, SEEN), as_of=SEEN)


class Child(int):
    pass


class ReplayTests(unittest.TestCase):
    def pending(self, **changes):
        self.assertIs(verify_renewal_replay(**(history() | changes)), WAIT)

    def test_original_decision_survives_late_read_and_restarts(self):
        for state in ("ready", "running"):
            data = history(state=state, event_changes=dict(actor_id="usr_"+ID, seq=2**63-1))
            saved = deepcopy(data)
            for at in (SEEN, SEEN+1, 10**12):
                self.assertIs(verify_renewal_replay(**(data | dict(as_of=at))), OK)
            self.assertEqual(data, saved)

    def test_old_and_new_grace_at_one_microsecond(self):
        for boundary, grace in ((BOUND, 80), (T0+55*S, 35)):
            for delta in (-1, 0, 1):
                data = history(decision=boundary+delta, grace=grace)
                self.assertIs(verify_renewal_replay(**data), OK if delta <= 0 else WAIT)

    def test_cap_and_creation_ttl(self):
        # Use a later previous signal so the old grace does not mask the absolute cap.
        before = replace(record().before, last_heartbeat_at=T0+60*S, lease_expires_at=T0+180*S)
        for delta in (-1, 0, 1):
            data = history(before=before, decision=T0+80*S+delta, maximum=80, expiry=T0+80*S)
            self.assertIs(verify_renewal_replay(**data), OK if delta <= 0 else WAIT)
        for wrong in (BOUND+80*S, BOUND+120*S+1, BOUND+120*S-1):
            self.assertIs(verify_renewal_replay(**history(expiry=wrong)), WAIT)

    def test_old_expiry_not_rescued_by_new_cap(self):
        before = replace(record().before, effective=LeaseLimits(60, 60, 60), lease_expires_at=T0+60*S)
        for delta in (-1, 0, 1):
            data = history(before=before, decision=T0+60*S+delta)
            self.assertIs(verify_renewal_replay(**data), OK if delta <= 0 else WAIT)

    def test_valid_later_state_cannot_replace_original(self):
        for change in (dict(intent_id=OTHER), dict(caller=OTHER), dict(request_ref=OTHER),
                       dict(effective_host_limit=19), dict(effective_student_limit=2),
                       dict(event_changes=dict(actor_id="usr_"+ID)), dict(state="running")):
            alternate = history(**change)
            self.assertIs(verify_renewal_replay(**alternate), OK)
            for key in ("expected", "commits", "visible"):
                self.pending(**{key: alternate[key]})
        original = history()
        later = history(before=original["expected"].after, decision=BOUND+20*S, registered_at=BOUND+16*S,
                        intent_id=OTHER, request_ref=UUID(int=9), tx=UUID(int=10), committed_at=BOUND+21*S,
                        event_changes=dict(event_id="evt_"+"1"*26, seq=2))
        self.assertIs(verify_renewal_replay(**original), OK)
        self.assertIs(verify_renewal_replay(**later), OK)
        self.assertIs(verify_renewal_replay(**(original | dict(visible=later["visible"]))), WAIT)
        self.assertIs(verify_renewal_replay(**(later | dict(visible=original["visible"]))), WAIT)

    def test_equal_invalid_records_do_not_prove_success(self):
        base = record()
        for change in (dict(operation="start"), dict(intent_id=ZERO), dict(registered_at=0),
                       dict(registered_at=BOUND+1), dict(effective_student_limit=0),
                       dict(effective_student_limit=21), dict(effective_host_limit=1001),
                       dict(effective_host_limit=200, effective_student_limit=101),
                       dict(after=replace(base.after, state="running")),
                       dict(after=replace(base.after, last_heartbeat_at=BOUND-1)),
                       dict(limits=LeaseLimits(100, 300, 80)),
                       dict(origin=replace(base.origin, binding=replace(base.origin.binding, generation=OTHER))),
                       dict(events=()), dict(events=base.events*2), dict(events=list(base.events))):
            self.assertIs(verify_renewal_replay(**history(**change)), WAIT)
        self.assertIs(verify_renewal_replay(**history(effective_student_limit=100, effective_host_limit=1000)), OK)

    def test_invalid_event_even_when_all_three_agree(self):
        for change in (dict(event_id="evt_bad"), dict(seq=0), dict(seq=2**63), dict(actor_id="student"),
                       dict(event_type="sandbox.ready"), dict(aggregate_type="session"), dict(visibility="teacher"),
                       dict(aggregate_id="sbn_"+"1"*26), dict(sandbox_id="sbn_"+"1"*26),
                       dict(session_id="ses_"+"1"*26), dict(created_at=-1), dict(created_at=COMMIT+1),
                       dict(lease_expires_at=BOUND+120*S+1)):
            self.assertIs(verify_renewal_replay(**history(event_changes=change)), WAIT)

    def test_exact_types_on_each_side(self):
        corrupted = replace(record().origin.binding, generation=UUID(int=True))
        for change in (dict(effective_student_limit=True), dict(decided_at=float(BOUND)),
                       dict(origin=replace(record().origin, binding=corrupted)),
                       dict(intent_id=UUID(int=Child(INTENT.int))), dict(event_changes=dict(seq=True)),
                       dict(before=replace(record().before, ready_at=True)),
                       dict(after=replace(record().after, ready_at=True))):
            alternate = history(**change)
            for key in ("expected", "commits", "visible"):
                self.pending(**{key: alternate[key]})

    def test_unique_transaction_and_independent_visibility(self):
        data = history()
        row, commit, view = data["expected"], data["commits"][0], data["visible"]
        self.assertIs(verify_renewal_replay(row, (replace(commit, record=row),), view, SEEN), WAIT)
        for commits in ((), (commit, commit), [commit]):
            self.pending(commits=commits)
        for field in ("intent_tx", "lease_tx", "event_tx"):
            self.pending(commits=(replace(commit, **{field: OTHER}),))
        for at in (BOUND-1, SEEN+1):
            self.pending(commits=(replace(commit, committed_at=at),))
        for bad in (None, replace(view, reader=WRITER), replace(view, tx=OTHER), replace(view, observed_at=COMMIT-1)):
            self.pending(visible=bad)
        for change in (dict(writer=ZERO), dict(lease_tx=UUID(int=Child(TX.int)))):
            self.pending(commits=(replace(commit, **change),))
        self.pending(as_of=SEEN-1)
        self.assertIs(verify_renewal_replay(row, (commit,), replace(view, record=row), SEEN), WAIT)
        self.assertIs(verify_renewal_replay(row, (commit,), replace(view, record=commit.record), SEEN), WAIT)

    def test_immutable_private_and_unknown_inputs(self):
        data = history()
        for obj, key in ((data["expected"], "operation"), (data["visible"], "reader"),
                         (data["commits"][0], "writer"), (record().events[0], "event_type")):
            self.assertNotIn(key, repr(obj))
            self.assertFalse(hasattr(obj, "__dict__"))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, key, None)
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(visible=object.__new__(RenewalView))
            self.pending(expected=object.__new__(RenewalRecord))
            self.pending(expected=record(operation="private-synthetic"))
            self.assertIs(verify_renewal_replay(**data), OK)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual({item.value for item in RenewalCheck}, {"recorded", "pending"})
