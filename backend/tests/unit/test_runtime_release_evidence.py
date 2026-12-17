"""§3.10.6: independent snapshots after heartbeat destruction, without I/O."""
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
    from cyberlab.sandbox_manager.cleanup_evidence import ResourceEvidence, ResourceTarget
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.release_evidence import (
        DestroyedEvent, ReleaseCheck, ReleaseCommit, ReleaseRecord, ReleaseView, verify_release_evidence,
    )
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

ZERO, GEN, ROOT, STOP, CHILD, OLD, NEW, CHECK, TX, WRITER, READER = (UUID(int=i) for i in range(11))
ID = "0" * 26
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)


def record():
    event = DestroyedEvent("evt_" + ID, 1, "sandbox.destroyed", "sandbox", B.sandbox_id, B.session_id,
                           None, "student", 10, B.sandbox_id, B.session_id, "heartbeat", True)
    return ReleaseRecord(B, ROOT, STOP, "heartbeat", 0, "destroyed", 10, 11, event)


def targets():
    return tuple(ResourceTarget(B, ROOT, kind, True, kind + "-synthetic")
                 for kind in ("container", "endpoint", "network"))


class Derived(str):
    pass


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.row = record()
        self.commit = ReleaseCommit(record(), None, TX, TX, TX, WRITER, 12)
        self.view = ReleaseView(record(), TX, READER, 13)
        old = ClaimRecord(B, CHILD, "container", 0, 1, 0, 1, OLD)
        new = replace(old, executor=NEW, epoch=2, claimed_at=4, revoked_at=5)
        evidence = (ClaimEvidence(old, "fenced", 2, CHECK, "not_executed", 3, CHECK),
                    ClaimEvidence(new, "stopped", 6, CHECK, "ended", 7, CHECK))
        resources = tuple(ResourceEvidence(t, "released", 10, CHECK) for t in targets())
        self.data = dict(expected=self.row, commits=(self.commit,), visible=self.view, targets=targets(),
                         resources=resources, claims=(new, old), claim_evidence=evidence, as_of=14)

    def pending(self, **changes):
        self.assertIs(verify_release_evidence(**(self.data | changes)), ReleaseCheck.PENDING)

    def aligned(self, row):
        return dict(expected=row, commits=(replace(self.commit, record=row),), visible=replace(self.view, record=row))

    def test_visible_once_or_reread_at_equal_boundaries(self):
        before = deepcopy(self.data)
        for at in (12, 13, 14):
            data = self.data | dict(visible=replace(self.view, observed_at=at), as_of=at)
            self.assertIs(verify_release_evidence(**data), ReleaseCheck.COMPLETE)
        row = replace(self.row, released_at=10, event=replace(self.row.event, actor_id="usr_" + "1"*26, seq=2**63-1))
        self.assertIs(verify_release_evidence(**(self.data | self.aligned(row))), ReleaseCheck.COMPLETE)
        same = self.data | self.aligned(row)
        same.update(commits=(replace(same["commits"][0], committed_at=10),),
                    visible=replace(same["visible"], observed_at=10), as_of=10)
        self.assertIs(verify_release_evidence(**same), ReleaseCheck.COMPLETE)
        self.assertEqual(self.data, before)

    def test_each_side_requires_exact_types_and_original_values(self):
        for change in (dict(binding=replace(B, scenario_version=True)), dict(reserved_at=False),
                       dict(stop_reason=Derived("heartbeat")), dict(released_at=11.0),
                       dict(binding=replace(B, generation=TX)), dict(parent_intent_id=TX), dict(stop_intent_id=TX)):
            self.reject_side(replace(self.row, **change))
        for change in (dict(seq=True), dict(network_reclaimed=1), dict(reason=Derived("heartbeat")),
                       dict(seq=2), dict(event_id="evt_"+"1"*26), dict(actor_id=B.student_id)):
            self.reject_side(replace(self.row, event=replace(self.row.event, **change)))

    def reject_side(self, row):
        for key, value in self.aligned(row).items():
            self.pending(**{key: value})

    def test_agreement_cannot_replace_valid_terminal_facts(self):
        for change in (dict(parent_intent_id=STOP), dict(stop_intent_id=ZERO), dict(parent_intent_id=TX),
                       dict(stop_reason="ttl"), dict(state="failed"), dict(state="orphaned"),
                       dict(binding=replace(B, sandbox_kind="code_exec")), dict(reserved_at=-1),
                       dict(reserved_at=11), dict(released_at=13), dict(destroyed_at=13),
                       dict(released_at=9), dict(destroyed_at=9)):
            self.pending(**self.aligned(replace(self.row, **change)))

    def test_incorrect_event_even_when_all_three_match(self):
        for change in (dict(event_id="evt_"+"9"*26), dict(seq=0), dict(seq=2**63),
                       dict(event_type="sandbox.reaped"), dict(event_type="sandbox.stopping"),
                       dict(aggregate_type="session"), dict(aggregate_id=B.session_id),
                       dict(session_id=B.sandbox_id), dict(visibility="teacher"), dict(actor_id=False),
                       dict(created_at=-1), dict(created_at=13), dict(sandbox_id="other"),
                       dict(payload_session_id="other"), dict(reason="admin"), dict(network_reclaimed=False)):
            event = replace(self.row.event, **change)
            self.pending(**self.aligned(replace(self.row, event=event)))

    def test_unknown_duplicate_prior_and_split_commits(self):
        for commits in ((), (None,), (self.commit, self.commit), [self.commit], "202", "notified"):
            self.pending(commits=commits)
        for field in ("event_tx", "state_tx", "slot_tx"):
            self.pending(commits=(replace(self.commit, **{field: GEN}),))
        for change in (dict(previous_released_at=0), dict(writer=ZERO), dict(committed_at=10),
                       dict(committed_at=12.0), dict(committed_at=14)):
            self.pending(commits=(replace(self.commit, **change),))

    def test_independent_committed_view(self):
        for invalid in (None, "committed", self.commit):
            self.pending(visible=invalid)
        for reader in (OLD, NEW, WRITER, ZERO, str(READER)):
            self.pending(visible=replace(self.view, reader=reader))
        for change in (dict(observed_at=11), dict(observed_at=15), dict(observed_at=13.0), dict(tx=GEN)):
            self.pending(visible=replace(self.view, **change))
        null_tx = replace(self.commit, state_tx=ZERO, slot_tx=ZERO, event_tx=ZERO)
        self.pending(commits=(null_tx,), visible=replace(self.view, tx=ZERO))
        self.pending(as_of=12)
        self.pending(as_of=14.0)

    def test_no_shortcuts_for_cleanup_or_in_flight_work(self):
        for key in ("targets", "resources", "claims", "claim_evidence"):
            self.pending(**{key: self.data[key][1:]})
            self.pending(**{key: "complete"})
        proofs = self.data["resources"]
        self.pending(resources=proofs[:2] + (replace(proofs[2], verified_at=11),))
        for i in range(3):
            items, evidence = list(targets()), list(proofs)
            items[i] = replace(items[i], applicable=False, resource_id=None)
            evidence[i] = ResourceEvidence(items[i], "not_applicable", 10, CHECK)
            self.pending(targets=tuple(items), resources=tuple(evidence))
        first, last = self.data["claim_evidence"]
        self.pending(claim_evidence=(first, replace(last, external_result=None)))

    def test_immutable_private_records_and_exception_handling(self):
        for obj, field in ((self.row, "event"), (self.view, "tx"), (self.commit, "writer"), (self.row.event, "seq")):
            self.assertFalse(hasattr(obj, "__dict__"))
            self.assertNotIn(ID, repr(obj))
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, None)
        output = io.StringIO()
        with self.assertNoLogs(level="DEBUG"), redirect_stdout(output), redirect_stderr(output):
            self.pending(expected=object.__new__(ReleaseRecord))
            self.pending(visible=object.__new__(ReleaseView))
            self.pending(expected=replace(self.row, state="synthetic-private"))
            self.assertIs(verify_release_evidence(**self.data), ReleaseCheck.COMPLETE)
        self.assertEqual(output.getvalue(), "")
        self.assertEqual({m.value for m in ReleaseCheck}, {"pending", "complete"})
