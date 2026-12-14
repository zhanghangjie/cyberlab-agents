"""Handwritten observations for selected R-062 cases, not runtime acceptance."""

import unittest

from runtime_transition_evidence import matches_transition


ACCESS = ("session_a", "sandbox_a", "range", "owner_a", "version_a", "generation_b", "access_a")
CLEANUP = ACCESS[:-1] + ("cleanup_a",)
ORIGIN = dict(prepare="first_verified", forward="once", status=200, upstream="complete_safe_origin")
ACTIVE = dict(ORIGIN, transaction="committed", activation="both_states_and_events_once")
DIRECT = dict(ACTIVE, commit_ack="verified", authorization="still_valid", response="once")
LOST = dict(ACTIVE, commit_ack="lost")
FOUND = dict(LOST, result="verified_original", authorization="still_valid", response="once")
RESTART = dict(stop="committed", restart="observed", old_executor="fenced", intent="verified_current",
               network="absent", endpoint="absent", container="absent")
DONE = dict(RESTART, effects="settled", terminal="destroyed_event_visible", slot="returned_once")


def rows(key, sample):
    return tuple((key, name, value) for name, value in sample.items())


class TransitionEvidenceTests(unittest.TestCase):
    def check_sample(self, key, sample, **invalid):
        observed = rows(key, sample)
        self.assertTrue(matches_transition(key, observed))
        for name, value in invalid.items():
            with self.subTest(changed=name):
                self.assertIn(name, sample)
                self.assertFalse(matches_transition(key, rows(key, dict(sample, **{name: value}))))
        for i, (_, name, _) in enumerate(observed):
            with self.subTest(signal=name):
                self.assertFalse(matches_transition(key, observed[:i] + observed[i + 1:]))
                self.assertFalse(matches_transition(key, observed[:i + 1] + observed[i:]))

    def test_verified_first_response(self):
        self.check_sample(ACCESS, DIRECT, prepare="unverified", forward="twice", upstream="truncated",
                          activation="partial", commit_ack="invalid", authorization="revoked")
        self.assertTrue(matches_transition(ACCESS, rows(ACCESS, dict(DIRECT, status=299))))
        for status in (True, "200", 200.0, 101, 300, 404, 503):
            self.assertFalse(matches_transition(ACCESS, rows(ACCESS, dict(DIRECT, status=status))))

    def test_failure_and_uncommitted_results(self):
        failed = dict(ORIGIN, status=302, transaction="unchanged", response="withheld")
        self.check_sample(ACCESS, failed, status=200, transaction="committed", response="once")
        aborted = dict(ORIGIN, transaction="not_committed", activation="none", response="withheld")
        self.check_sample(ACCESS, aborted, activation="both_states_and_events_once", response="once")

    def test_lost_ack_only_verified_original_allows_release(self):
        self.check_sample(ACCESS, FOUND, result="unknown", authorization="expired",
                          transaction="not_committed", forward="twice", commit_ack="verified")
        unknown = dict(LOST, result="unknown", response="withheld")
        self.check_sample(ACCESS, unknown, response="once", activation="none", transaction="unknown")

    def test_cross_binding_and_stale_generation(self):
        for key, sample in ((ACCESS, FOUND), (CLEANUP, DONE)):
            observed = rows(key, sample)
            for index, other in enumerate(("session_b", "sandbox_b", "code_exec", "owner_b",
                                           "version_b", "generation_a", "other_operation")):
                stale = key[:index] + (other,) + key[index + 1:]
                for i, (_, name, value) in enumerate(observed):
                    mixed = observed[:i] + ((stale, name, value),) + observed[i + 1:]
                    self.assertFalse(matches_transition(key, mixed))

    def test_recovery_and_release_once(self):
        self.check_sample(CLEANUP, DONE, old_executor="unknown", intent="stale", network="present",
                          endpoint="present", container="remaining", effects="pending",
                          terminal="unknown", slot="returned_twice")
        held = dict(RESTART, terminal="unknown", slot="held")
        self.check_sample(CLEANUP, held, slot="returned_once")
        pending = dict(RESTART, container="remaining", terminal="pending", slot="held")
        self.check_sample(CLEANUP, pending, slot="returned_once")

    def test_ordering(self):
        for key, sample, left, right in (
            (ACCESS, DIRECT, "prepare", "forward"),
            (ACCESS, FOUND, "commit_ack", "result"),
            (ACCESS, FOUND, "result", "response"),
            (CLEANUP, DONE, "old_executor", "intent"),
            (CLEANUP, DONE, "container", "terminal"),
            (CLEANUP, DONE, "terminal", "slot"),
        ):
            swapped = list(rows(key, sample))
            i, j = list(sample).index(left), list(sample).index(right)
            swapped[i], swapped[j] = swapped[j], swapped[i]
            self.assertFalse(matches_transition(key, tuple(swapped)))
