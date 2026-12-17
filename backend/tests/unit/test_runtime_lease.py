"""§3.10.7. Synthetic microsecond readings, no clock or renewal action."""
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
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ID = "0" * 26
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, UUID(int=1))
T0, S = 1, 1_000_000
CREATED = LeaseLimits(120, 300, 50)
ORIGIN = LeaseOrigin(B, T0, CREATED)
INITIAL = LeaseSnapshot(B, "ready", T0, None, T0+120*S, CREATED)
ACTIVE = LeaseSnapshot(B, "running", T0, T0+40*S, T0+160*S, LeaseLimits(200, 400, 100))
OK = LeaseCheck.WITHIN_LIMITS


class Text(str):
    pass


class LeaseTests(unittest.TestCase):
    def boundary(self, snapshot, at, after, mode="reconcile", current=None):
        for delta, result in ((-1, OK), (0, OK), (1, after)):
            with self.subTest(at=at, delta=delta, mode=mode):
                self.assertIs(check_lease(ORIGIN, snapshot, at+delta, mode, current), result)

    def test_initial_grace_starts_at_original_ready(self):
        for _ in range(2):
            self.boundary(INITIAL, T0+50*S, LeaseCheck.HEARTBEAT)
        self.assertIs(check_lease(ORIGIN, INITIAL, T0+120*S, "renew", None), LeaseCheck.HEARTBEAT)
        self.assertIs(check_lease(ORIGIN, INITIAL, T0+120*S+1, "renew", None), LeaseCheck.TTL)
        self.pending(replace(INITIAL, effective=replace(CREATED, heartbeat_grace_seconds=60)))

    def test_zero_timestamp_is_a_signal(self):
        origin = replace(ORIGIN, ready_at=0)
        ready = replace(INITIAL, ready_at=0, lease_expires_at=120*S)
        self.assertIs(check_lease(origin, ready, 0, "reconcile", None), OK)
        self.pending(ready, origin, at=False)
        active = replace(ready, last_heartbeat_at=0, effective=LeaseLimits(180, 400, 160))
        self.assertIs(check_lease(origin, active, 120*S, "renew", LeaseLimits(180, 400, 160)), OK)
        self.assertIs(check_lease(origin, active, 120*S+1, "reconcile", None), LeaseCheck.TTL)

    def test_committed_grace_and_deadlines(self):
        self.boundary(ACTIVE, T0+140*S, LeaseCheck.HEARTBEAT)
        longer = replace(ACTIVE, effective=LeaseLimits(200, 400, 180))
        self.boundary(longer, T0+160*S, LeaseCheck.TTL)
        capped = replace(ACTIVE, effective=LeaseLimits(60, 70, 31), lease_expires_at=T0+70*S)
        self.boundary(capped, T0+70*S, LeaseCheck.TTL)
        last = replace(capped, last_heartbeat_at=T0+70*S)
        self.assertIs(check_lease(ORIGIN, last, T0+70*S, "reconcile", None), OK)
        self.pending(replace(last, last_heartbeat_at=T0+70*S+1))

    def test_renew_rechecks_only_new_cap_and_grace(self):
        self.boundary(ACTIVE, T0+70*S, LeaseCheck.TTL, "renew", LeaseLimits(60, 70, 31))
        self.boundary(ACTIVE, T0+71*S, LeaseCheck.HEARTBEAT, "renew", LeaseLimits(60, 300, 31))
        self.boundary(ACTIVE, T0+71*S, LeaseCheck.TTL, "renew", LeaseLimits(60, 71, 31))
        # Current TTL only constrains its own configuration group.
        self.boundary(ACTIVE, T0+100*S, LeaseCheck.HEARTBEAT, "renew", LeaseLimits(60, 300, 60))
        self.assertIs(check_lease(ORIGIN, ACTIVE, T0+120*S, "reconcile", LeaseLimits(60, 60, 31)), OK)

    def test_committed_reason_wins_before_new_configuration(self):
        for config in (LeaseLimits(60, 60, 31), LeaseLimits(14_400, 14_400, 3600), None,
                       object.__new__(LeaseLimits)):
            self.assertIs(check_lease(ORIGIN, ACTIVE, T0+140*S+1, "renew", config), LeaseCheck.HEARTBEAT)
            self.assertIs(check_lease(ORIGIN, ACTIVE, T0+160*S+1, "renew", config), LeaseCheck.TTL)
        self.assertIs(check_lease(ORIGIN, ACTIVE, T0+40*S, "reconcile", object.__new__(LeaseLimits)), OK)

    def pending(self, snapshot=ACTIVE, origin=ORIGIN, at=T0+80*S, mode="reconcile"):
        self.assertIs(check_lease(origin, snapshot, at, mode, CREATED), LeaseCheck.PENDING)

    def test_independent_configuration_validation(self):
        for valid in (LeaseLimits(60, 60, 31), LeaseLimits(14_400, 14_400, 3600)):
            self.assertIs(check_lease(ORIGIN, INITIAL, T0, "renew", valid), OK)
        for invalid in (None, object.__new__(LeaseLimits), LeaseLimits(59, 300, 31), LeaseLimits(120, 119, 50),
                        LeaseLimits(120, 14_401, 50), LeaseLimits(120, 300, 30), LeaseLimits(120, 300, 121),
                        LeaseLimits(5000, 5000, 3601), LeaseLimits(120.0, 300, 50), LeaseLimits(120, 300.0, 50),
                        LeaseLimits(120, 300, False)):
            self.pending(origin=replace(ORIGIN, created=invalid))
            self.pending(replace(ACTIVE, effective=invalid))
            self.assertIs(check_lease(ORIGIN, INITIAL, T0, "renew", invalid), LeaseCheck.PENDING)

    def test_binding_and_source_must_match(self):
        for change in (dict(generation=UUID(int=2)), dict(scenario_version=2), dict(sandbox_kind="code_exec"),
                       dict(session_id="ses_"+"1"*26), dict(student_id="usr_"+"1"*26),
                       dict(scenario_id="scn_"+"1"*26), dict(sandbox_id="sbn_"+"1"*26)):
            self.pending(replace(ACTIVE, binding=replace(B, **change)))
        for binding in (replace(B, generation=UUID(int=0)), replace(B, scenario_version=True),
                        replace(B, sandbox_kind="code_exec"), replace(B, session_id="invalid"), None):
            self.pending(replace(ACTIVE, binding=binding), replace(ORIGIN, binding=binding))
        self.pending(replace(ACTIVE, ready_at=T0+1))
        self.pending(origin=replace(ORIGIN, ready_at=True))
        self.pending(replace(ACTIVE, ready_at=True))

    def test_subclasses_are_not_contract_values(self):
        class Limits(LeaseLimits):
            pass

        class Snapshot(LeaseSnapshot):
            pass

        class Origin(LeaseOrigin):
            pass

        self.pending(origin=Origin(B, T0, CREATED))
        self.pending(Snapshot(B, "ready", T0, None, T0+120*S, CREATED), at=T0)
        self.pending(replace(ACTIVE, effective=Limits(200, 400, 100)))

    def test_invalid_time_state_and_mode(self):
        for at in (True, -1, float(T0+80*S), T0+40*S-1):
            self.pending(at=at)
        for mode in ("", "NEW", Text("reconcile"), None):
            self.pending(mode=mode)
        for state in ("stopping", "destroyed", Text("running"), None):
            self.pending(replace(ACTIVE, state=state))
        for expiry in (ACTIVE.lease_expires_at+1, ACTIVE.lease_expires_at-1, float(ACTIVE.lease_expires_at)):
            self.pending(replace(ACTIVE, lease_expires_at=expiry))
        self.pending(replace(INITIAL, last_heartbeat_at=True), at=T0)
        self.pending(replace(INITIAL, last_heartbeat_at=T0-1, lease_expires_at=120*S), at=T0)
        self.pending(replace(INITIAL, ready_at=-1, lease_expires_at=120*S-1), replace(ORIGIN, ready_at=-1), at=0)

    def test_immutable_inputs_and_private_result(self):
        for obj, field in ((ORIGIN, "ready_at"), (CREATED, "lease_ttl_seconds"), (ACTIVE, "state")):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(field, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        self.assertEqual({x.value for x in LeaseCheck}, {"pending", "within_limits", "ttl", "heartbeat"})
        before = deepcopy((ORIGIN, ACTIVE, CREATED))
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(None)
            self.pending(object.__new__(LeaseSnapshot))
            self.pending(origin=object.__new__(LeaseOrigin))
            self.pending(replace(ACTIVE, state="private-synthetic"))
            self.assertIs(check_lease(ORIGIN, ACTIVE, T0+40*S, "renew", CREATED), OK)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual((ORIGIN, ACTIVE, CREATED), before)
