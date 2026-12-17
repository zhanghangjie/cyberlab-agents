"""US-019–021 §3.10: one synthetic generation, no runtime or release authority."""
import unittest
from dataclasses import replace
from uuid import UUID

import test_runtime_release_evidence as release
import test_runtime_stop_evidence as stop
from cyberlab.sandbox_manager.cleanup_evidence import ResourceCheck, verify_cleanup_evidence
from cyberlab.sandbox_manager.lease import LeaseCheck, LeaseSnapshot, check_lease
from cyberlab.sandbox_manager.recovery import ClaimCheck, verify_claims
from cyberlab.sandbox_manager.release_evidence import ReleaseCheck, verify_release_evidence
from cyberlab.sandbox_manager.stop_evidence import StopHistory, check_stop_evidence

GRACE = 50_000_000
STOPPED = GRACE + 2
CLEAN = STOPPED + 20
LATE = 120_000_001


def stopped(at, reason="heartbeat"):
    return stop.sample(at, stop.RUNNING, stop_reason=reason, stop_intent_id=release.STOP,
                       tx=UUID(int=21), committed_at=STOPPED)


def terminal(**changes):
    # Independent snapshots share the same timeline and first stop, not the same objects.
    event = replace(release.record().event, created_at=CLEAN + 1)
    return replace(release.record(), destroyed_at=CLEAN, released_at=CLEAN, event=event, **changes)


def commit(row):
    return release.ReleaseCommit(row, None, release.TX, release.TX, release.TX, release.WRITER, CLEAN + 2)


def visible(row):
    return release.ReleaseView(row, release.TX, release.READER, CLEAN + 3)


def claims():
    return tuple(release.ClaimRecord(release.B, release.CHILD, kind, 0, 1,
                                     STOPPED + 4 + i*4, STOPPED + 5 + i*4, release.NEW)
                 for i, kind in enumerate(("container", "endpoint", "network")))


def inventory():
    proof = tuple(release.ClaimEvidence(c, "stopped", c.revoked_at + 1, release.CHECK,
                                        "ended", c.revoked_at + 2, release.CHECK) for c in claims())
    resources = tuple(release.ResourceEvidence(t, "released", CLEAN, release.CHECK)
                      for t in release.targets())
    return dict(targets=release.targets(), resources=resources, claims=claims(), claim_evidence=proof)


def verify(row, **changes):
    args = dict(expected=row, commits=(commit(terminal()),), visible=visible(terminal()),
                as_of=CLEAN + 3, **inventory())
    return verify_release_evidence(**(args | changes))


class LifecycleChainTests(unittest.TestCase):
    def test_heartbeat_stop_survives_late_observation_and_independent_release_read(self):
        origin = stop.origin(stop.RUNNING)
        lease = LeaseSnapshot(release.B, "running", 0, None, 120_000_000, origin.lease.created)
        for at, expected in ((GRACE, LeaseCheck.WITHIN_LIMITS), (GRACE + 1, LeaseCheck.HEARTBEAT)):
            self.assertIs(check_lease(origin.lease, lease, at, "reconcile", None), expected)

        # After the first stop, inspect the recorded reason only. Never recompute an active lease.
        history = StopHistory((stopped(STOPPED + 1),), (stopped(STOPPED + 2),))
        current = stopped(LATE)
        self.assertIs(check_stop_evidence(origin, current, history, LATE), stop.R.STOP_RECORDED)
        self.assertIs(check_stop_evidence(origin, stopped(LATE, "ttl"), history, LATE), stop.R.PENDING)
        row = terminal()
        self.assertEqual(origin.lease.binding, row.binding)
        self.assertEqual((current.record.stop_intent_id, current.record.stop_reason),
                         (row.stop_intent_id, row.stop_reason))
        data = inventory()
        self.assertTrue(all(c.claimed_at > current.record.committed_at for c in data["claims"]))
        self.assertIs(verify_claims(row.binding, data["claims"], data["claim_evidence"], CLEAN),
                      ClaimCheck.COMPLETE)
        self.assertIs(verify_cleanup_evidence(row.binding, row.parent_intent_id, data["targets"],
                                             data["resources"], data["claims"], data["claim_evidence"],
                                             CLEAN), ResourceCheck.COMPLETE)
        self.assertIs(verify(row, as_of=CLEAN + 2), ReleaseCheck.PENDING)
        self.assertIs(verify(row), ReleaseCheck.COMPLETE)
        self.assertIs(verify(row, as_of=LATE), ReleaseCheck.COMPLETE)

    def test_each_missing_or_inconsistent_link_prevents_release_confirmation(self):
        data = inventory()
        row = terminal()
        for changes in (dict(visible=None), dict(commits=()),
                        dict(claim_evidence=data["claim_evidence"][:-1]),
                        dict(resources=data["resources"][:-1]),
                        dict(visible=visible(terminal(stop_intent_id=UUID(int=30)))),
                        dict(commits=(commit(terminal(binding=replace(release.B, generation=UUID(int=31)))),)),
                        dict(commits=(replace(commit(terminal()), slot_tx=UUID(int=32)),))):
            self.assertIs(verify(row, **changes), ReleaseCheck.PENDING)

        # Even three matching projections cannot validate a premature release or a misbound event.
        for invalid in (replace(row, released_at=CLEAN - 1),
                        replace(row, event=replace(row.event, payload_session_id="ses_" + "1"*26))):
            self.assertIs(verify(invalid, commits=(commit(replace(invalid)),),
                                 visible=visible(replace(invalid))), ReleaseCheck.PENDING)
