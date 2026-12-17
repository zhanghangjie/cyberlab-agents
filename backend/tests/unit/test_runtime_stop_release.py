"""§3.10.14: two independently valid histories may disagree about one heartbeat stop."""
import unittest
from dataclasses import replace
from uuid import UUID

import test_runtime_release_evidence as release
import test_runtime_stop_evidence as stop
from cyberlab.sandbox_manager.stop_release import verify_stopped_release

T = 51_000_000
NOW = T + 20
R = release.ReleaseCheck


def stopped(*, generation=stop.GEN, **changes):
    base = stop.origin(gen=generation)
    origin = replace(base, lease=replace(base.lease, ready_at=10), committed_at=11)
    facts = dict(original=origin, stop_intent_id=UUID(int=3), stop_reason="heartbeat",
                 committed_at=T, tx=UUID(int=20)) | changes
    first = stop.sample(facts["committed_at"], **facts)
    return dict(origin=origin, snapshot=stop.sample(NOW, **facts), history=stop.StopHistory((first,), ()))


def released(*, reserved=0, event_time=T + 10, first_check=T):
    def record():
        return replace(release.record(), reserved_at=reserved, destroyed_at=T + 10, released_at=T + 11,
                       event=replace(release.record().event, created_at=event_time))

    tx = release.TX
    commit = release.ReleaseCommit(record(), None, tx, tx, tx, release.WRITER, T + 12)
    view = release.ReleaseView(record(), tx, release.READER, T + 13)
    create = release.ClaimRecord(release.B, release.CHILD, "container", 0, 1, 1, 2, release.OLD)
    proof = release.ClaimEvidence(create, "stopped", 3, release.CHECK, "ended", 4, release.CHECK)
    resources = tuple(release.ResourceEvidence(target, "released", first_check if i == 0 else T + i, release.CHECK)
                      for i, target in enumerate(release.targets()))
    return dict(expected=record(), commits=(commit,), visible=view, targets=release.targets(),
                resources=resources, claims=(create,), claim_evidence=(proof,), as_of=NOW)


class StopReleaseTests(unittest.TestCase):
    def test_creation_before_stop_and_late_reread(self):
        self.assertIs(verify_stopped_release(**stopped(), **released()), R.COMPLETE)

    def test_separately_valid_projections_cannot_substitute_for_linkage(self):
        for left, right in (
            (stopped(generation=stop.OTHER), released()),
            (stopped(stop_intent_id=stop.OTHER), released()),
            (stopped(stop_reason="admin"), released()),
            (stopped(tx=release.TX), released()),
            (stopped(committed_at=T + 15), released()),
            (stopped(), released(reserved=11)),
            (stopped(), released(event_time=T - 1)),
            (stopped(), released(first_check=T - 1)),
        ):
            with self.subTest():
                result = stop.check_stop_evidence(left["origin"], left["snapshot"], left["history"], NOW)
                self.assertIs(result, stop.R.STOP_RECORDED)
                self.assertIs(release.verify_release_evidence(**right), R.COMPLETE)
                self.assertIs(verify_stopped_release(**left, **right), R.PENDING)

    def test_unknown_history_or_view(self):
        args = stopped() | released()
        for name in ("history", "snapshot", "visible"):
            with self.subTest(name=name):
                self.assertIs(verify_stopped_release(**(args | {name: None})), R.PENDING)
