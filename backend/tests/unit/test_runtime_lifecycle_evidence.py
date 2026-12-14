"""Independent hand-written R-063 observations. No simulated clocks or services."""

import unittest

from runtime_lifecycle_evidence import backoff, recovered, timing


HISTORY = (("g2", "cleanup", 0, 10, 13, 14), ("g2", "cleanup", 1, 14, 18, 21),
           ("g2", "cleanup", 2, 22, 29, 38), ("g2", "cleanup", 3, 38, 43, -1))
PROOF = dict(old_issuer="disabled", independent="verified", revoked_epoch=2)


def rows(facts, intent="cleanup"):
    return tuple(("g2", intent, 3, key, value) for key, value in facts.items())


class LifecycleEvidenceTests(unittest.TestCase):
    def verify(self, check, facts, **invalid):
        intent = "time" if check is timing else "cleanup"
        sample = rows(facts, intent)
        self.assertTrue(check(sample), facts)
        for i, (_, _, _, key, value) in enumerate(sample):
            with self.subTest(signal=key):
                self.assertFalse(check(sample[:i] + sample[i+1:]))
                self.assertFalse(check(sample[:i+1] + sample[i:]))
                for generation, operation, epoch, changed in (
                    ("g1", intent, 3, value), ("g2", "other", 3, value),
                    ("g2", intent, 2, value), ("g2", intent, 3, True),
                    ("g2", intent, 3, invalid.get(key, "corrupt")),
                ):
                    replacement = (generation, operation, epoch, key, changed)
                    self.assertFalse(check(sample[:i] + (replacement,) + sample[i+1:]))

    def test_start_and_credential_deadlines(self):
        for lock, state in ((1019, "ready"), (1020, "failed"), (1021, "failed")):
            self.verify(timing, dict(case="start", arrived=990, locked=lock, state=state))
        for lock, valid in ((1179, 1), (1180, 0), (1181, 0)):
            self.verify(timing, dict(case="credential", arrived=1179, locked=lock, valid=valid),
                        valid=1-valid)

    def test_deadlines_and_snapshot(self):
        # T0 1000, creation TTL 300. New cap/grace pairs use a valid current TTL.
        for previous, lock, cap, grace, reason, expiry, heartbeat, events in (
            (0, 1180, 600, 180, "none", 1480, 1180, 1),
            (0, 1181, 600, 300, "heartbeat", 1300, 0, 0),
            (0, 1181, 120, 90, "heartbeat", 1300, 0, 0),
            (0, 1301, 600, 180, "ttl", 1300, 0, 0),
            (0, 1121, 120, 90, "ttl", 1300, 0, 0),
            (0, 1091, 600, 90, "heartbeat", 1300, 0, 0),
            (0, 1090, 120, 90, "none", 1120, 1090, 1),
            (1150, 1160, 600, 180, "none", 1460, 1160, 1),
            (1300, 1400, 600, 180, "none", 1600, 1400, 1),
            (1450, 1600, 600, 180, "none", 1600, 1600, 1),
            (1450, 1601, 900, 180, "ttl", 1600, 1450, 0),
        ):
            sample = dict(case="renew", arrived=previous or 1000, locked=lock, heartbeat=previous,
                          cap=cap, current_ttl=100 if cap == 120 else 360, grace=grace,
                          reason=reason, expires=expiry,
                          heartbeat_after=heartbeat, renewed=events)
            self.verify(timing, sample, expires=expiry+1, renewed=1-events)

    def test_limits_at_renewal(self):
        sample = dict(case="renew", arrived=1000, locked=1010, heartbeat=0, renewed=1,
                      reason="none", heartbeat_after=1010, current_ttl=60)
        self.verify(timing, dict(sample, cap=60, grace=31, expires=1060), cap=59, grace=30)
        self.verify(timing, dict(sample, cap=14400, current_ttl=3600, grace=3600, expires=1310),
                    cap=14401, grace=3601)
        self.assertFalse(timing(rows(dict(sample, cap=60, grace=61, expires=1060), "time")))
        # An updated TTL of 180 must not shorten the original 300-second lease.
        fresh = dict(sample, cap=600, current_ttl=180, grace=90, expires=1310)
        self.verify(timing, fresh, expires=1190, grace=181, current_ttl=601)
        self.assertFalse(timing(rows(dict(fresh, current_ttl=59, grace=31), "time")))

    def test_already_committed_or_ineligible(self):
        for case in ("scan", "stop_won", "invalid", "replayed"):
            sample = dict(case=case, arrived=1140, locked=1200, heartbeat=1150, cap=120,
                          current_ttl=100, grace=90, expires=1450, heartbeat_after=1150, renewed=0,
                          reason="original_stop" if case == "stop_won" else "none")
            self.verify(timing, sample, renewed=1, heartbeat_after=1200, expires=1500)

    def test_shared_backoff_after_restart(self):
        for index, before, remaining, due in ((1, 13, 1, 14), (2, 19, 2, 21), (3, 31, 7, 38)):
            def check(sample, history=HISTORY[:index]):
                return backoff(history, sample)
            self.verify(check, dict(restart=before, wait=remaining, claims=0, slot="held"),
                        claims=1, wait=0)
            for now in (due, due+30):
                self.verify(check, dict(restart=now, round=index, claims=1, slot="held"),
                            round=0, claims=2)

    def test_exhaustion_and_corrupt_history(self):
        exhausted = dict(restart=100, state="orphaned", alert=1, claims=0, slot="held")
        self.verify(lambda sample: backoff(HISTORY, sample), exhausted, claims=1, alert=0)
        for i, record in enumerate(HISTORY):
            for j, value in enumerate(("g1", "other", True, 50, 0, 44)):
                bad = record[:j] + (value,) + record[j+1:]
                history = HISTORY[:i] + (bad,) + HISTORY[i+1:]
                self.assertFalse(backoff(history, rows(exhausted)))
        for history in (HISTORY[1:], HISTORY + HISTORY[-1:], HISTORY[:1] + HISTORY):
            self.assertFalse(backoff(history, rows(exhausted)))
        early = HISTORY[:1] + (("g2", "cleanup", 1, 13, 18, 21),) + HISTORY[2:]
        self.assertFalse(backoff(early, rows(exhausted)))
        self.assertFalse(backoff(HISTORY, rows(dict(exhausted, restart=42))))

    def test_fenced_step_reclaim(self):
        reclaim = dict(PROOF, action="reclaim", external="never_executed",
                       step="pending", claims=1, slot="held")
        self.verify(recovered, reclaim, old_issuer="timeout", external="settled",
                    claims=2, step="completed", independent="self")
        for status in ("pending", "unknown"):
            self.verify(recovered, dict(PROOF, action="hold", external=status,
                                        claims=0, slot="held"), claims=1, slot="returned")

    def test_release_and_later_reconciliation(self):
        for source in ("stopping", "failed", "orphaned"):
            for kind, resource in (("range", "absent"), ("code_exec", "not_applicable")):
                sample = dict(PROOF, action="release", source=source, kind=kind,
                              external="settled", claims=0, container="absent", network=resource,
                              endpoint=resource, pending=0, prior_release=0,
                              terminal="event_and_release_visible", releases=1)
                self.verify(recovered, sample, old_issuer="lost", external="unknown", claims=1,
                            pending=1, prior_release=1, releases=2, terminal="202",
                            container="present", network="present", endpoint="present")
