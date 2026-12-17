"""§3.10.4–6. Offline retry timing and independent evidence of heartbeat destruction."""
import sys
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[2] / "src"), *sys.path]):
    from cyberlab.sandbox_manager.cleanup import (
        CleanupRound, CleanupTiming, ExpectedRound, RoundEvidence, TimingStatus, check_cleanup_timing,
    )
    from cyberlab.sandbox_manager.cleanup_evidence import (
        ResourceCheck, ResourceEvidence, ResourceTarget, verify_cleanup_evidence,
    )
    from cyberlab.sandbox_manager.recovery import ClaimEvidence, ClaimRecord
    from cyberlab.sandbox_manager.release_evidence import (
        DestroyedEvent, ReleaseCheck, ReleaseCommit, ReleaseRecord, ReleaseView, verify_release_evidence,
    )
    from cyberlab.sandbox_manager.runtime import RuntimeBinding

GEN, STOP, ROOT, CHECK, TX, WRITER, READER = (UUID(int=i) for i in range(1, 8))
ID = "0" * 26
B = RuntimeBinding("ses_" + ID, "sbn_" + ID, "range", "usr_" + ID, "scn_" + ID, 1, GEN)
# Heartbeat stop is registered before 100. Only the network step needs retries.
PREFIX = ((0, 100, 110, 1_000_110), (1, 1_000_120, 1_000_130, 4_000_130))
EXHAUSTED = PREFIX + ((2, 4_000_150, 4_000_160, 13_000_160), (3, 13_000_170, 13_000_180, None))
KINDS = ("container", "endpoint", "network")


def claim(number, start, step):
    return ClaimRecord(B, UUID(int=10+number), step, number, 1, start+1, start+2, UUID(int=20+number))


def proof(number, start, step):
    return ClaimEvidence(claim(number, start, step), "stopped", start+3, CHECK, "ended", start+4, CHECK)


def history(schedule):
    inventory, evidence = [], []
    for number, start, failure, due in schedule:
        steps = KINDS if number == 0 else ("network",)
        intent = UUID(int=10+number)
        inventory.append(ExpectedRound(
            CleanupRound(B, ROOT, intent, number, start, failure),
            tuple(claim(number, start, step) for step in steps)))
        evidence.append(RoundEvidence(
            CleanupRound(B, ROOT, intent, number, start, failure),
            tuple(proof(number, start, step) for step in steps), due))
    return tuple(inventory), tuple(evidence)


def details(inventory, evidence, kinds, verified):
    return dict(
        claims=tuple(c for row in inventory for c in row.claims),
        claim_evidence=tuple(c for row in evidence for c in row.claims),
        targets=tuple(ResourceTarget(B, ROOT, k, True, "test-" + k) for k in KINDS),
        resources=tuple(ResourceEvidence(ResourceTarget(B, ROOT, k, True, "test-" + k),
                                         "released", verified, CHECK) for k in kinds),
    )


def terminal(at):
    event = DestroyedEvent("evt_" + ID, 1, "sandbox.destroyed", "sandbox", B.sandbox_id, B.session_id,
                           None, "student", at, B.sandbox_id, B.session_id, "heartbeat", True)
    return ReleaseRecord(B, ROOT, STOP, "heartbeat", 1, "destroyed", at, at, event)


class RetryReleaseTests(unittest.TestCase):
    def test_restart_does_not_substitute_for_release_evidence(self):
        cases = ((PREFIX, 4_000_130, CleanupTiming(TimingStatus.DUE, 0)),
                 (EXHAUSTED, 13_000_190, CleanupTiming(TimingStatus.EXHAUSTED, None)))
        for schedule, now, timing in cases:
            with self.subTest(status=timing.status):
                rows, proofs = history(schedule)
                data = details(rows, proofs, KINDS[:2], now-1)
                before = deepcopy((rows, proofs, data))
                for at in (now, now+1):
                    self.assertEqual(check_cleanup_timing(B, ROOT, rows, proofs, at), timing)
                    self.assertIs(verify_cleanup_evidence(
                        B, ROOT, data["targets"], data["resources"], data["claims"], data["claim_evidence"], at,
                    ), ResourceCheck.PENDING)
                    # Neither failure snapshot has a known commit or independent read.
                    self.assertIs(verify_release_evidence(terminal(now), (), None, **data, as_of=at),
                                  ReleaseCheck.PENDING)
                self.assertEqual((rows, proofs, data), before)

    def test_successful_retry_and_independent_reread(self):
        # Separate continuation after the same two failures, no exhausted tail.
        rows, proofs = history(PREFIX)
        self.assertEqual(check_cleanup_timing(B, ROOT, rows, proofs, 4_000_130),
                         CleanupTiming(TimingStatus.DUE, 0))
        data = details(rows, proofs, KINDS, 4_000_155)
        data["claims"] += (claim(2, 4_000_140, "network"),)
        data["claim_evidence"] += (proof(2, 4_000_140, "network"),)
        expected = terminal(4_000_160)
        commit = ReleaseCommit(terminal(4_000_160), None, TX, TX, TX, WRITER, 4_000_170)
        view = ReleaseView(terminal(4_000_160), TX, READER, 4_000_180)
        snapshot = dict(expected=expected, commits=(commit,), visible=view, as_of=4_000_180, **data)
        before = deepcopy(snapshot)
        self.assertIs(verify_release_evidence(**snapshot), ReleaseCheck.COMPLETE)
        reread = ReleaseView(terminal(4_000_160), TX, READER, 4_000_190)
        self.assertIs(verify_release_evidence(**(snapshot | dict(visible=reread, as_of=4_000_190))),
                      ReleaseCheck.COMPLETE)
        _, exhausted_proofs = history(EXHAUSTED)
        mixed = data["claim_evidence"][:-1] + exhausted_proofs[2].claims
        self.assertLess(mixed[-1].external_verified_at, data["resources"][0].verified_at)
        last = data["claim_evidence"][-1]
        wrong_generation = replace(last.record, binding=replace(B, generation=UUID(int=91)))
        stale = data["claim_evidence"][:-1] + (replace(last, record=wrong_generation),)
        self.assertIs(verify_release_evidence(**(snapshot | dict(claim_evidence=stale))), ReleaseCheck.PENDING)
        for change in (dict(claim_evidence=mixed), dict(commits=(commit, commit)), dict(visible=None),
                       dict(visible=replace(view, tx=UUID(int=90))),
                       dict(resources=data["resources"][:-1]),
                       dict(claim_evidence=data["claim_evidence"][1:])):
            with self.subTest(field=next(iter(change))):
                self.assertIs(verify_release_evidence(**(snapshot | change)), ReleaseCheck.PENDING)
        self.assertEqual(snapshot, before)
