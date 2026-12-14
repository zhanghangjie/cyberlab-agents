"""Offline checks on invented records only, never a runtime acceptance result."""

import unittest

from runtime_evidence import matches_example


def case(name, family="ipv4", phase="first_access"):
    return name, "fixture_b", "instance_a", family, phase


def records(key, sample):
    return tuple((key, name, value) for name, value in sample.items())


BLOCK = dict(control="reachable", boundary="unchanged", restricted="denied", target="no_delivery")
DNS = dict(BLOCK, control="local_answer", resolver="failure_observed", forwarding="none", fallback="none")
SCENE = dict(platform_credentials="absent_at_scene", cookie_origin="verified_scene_only",
             response_scope="confined")
DENIED = dict(**BLOCK, **SCENE, activation="none", lease_extension="none")
ALLOWED = dict(SCENE, owner="current", ticket="valid", port="declared", proxy="ready",
               target="authorized_delivery")
RANGE = case("range_reap", "none", "cleanup")
TEMP = case("code_exec_cleanup", "none", "cleanup")
TERMINAL = dict(ledger="destroyed", event="destroyed", commit="visible", slot_return="once")
REAP = dict(admin="authorized", ownership="verified_current", request="accepted",
            stopping_access="denied", stopping_renewal="denied", container="absent",
            proxy_endpoint="removed", network="removed", network_reclaimed="yes", **TERMINAL)
CLEAN = dict(ownership="verified_current", container="absent", proxy_endpoint="absent",
             network="never_assigned", network_reclaimed="no", range="unaffected", **TERMINAL)


class SyntheticEvidenceTests(unittest.TestCase):
    def check_complete(self, key, sample):
        rows = records(key, sample)
        self.assertTrue(matches_example(key, rows))
        for i, (_, name, _) in enumerate(rows):
            with self.subTest(case=key, missing_or_invalid=name):
                rest = rows[:i] + rows[i + 1:]
                self.assertFalse(matches_example(key, rest))
                self.assertFalse(matches_example(key, rows + (rows[i],)))
                self.assertFalse(matches_example(key, records(key, dict(sample, **{name: "unknown"}))))

    def reject_changes(self, key, sample, **changes):
        for field, value in changes.items():
            with self.subTest(case=key, changed=field):
                self.assertIn(field, sample)
                self.assertFalse(matches_example(key, records(key, dict(sample, **{field: value}))))

    def test_control_denial_and_target(self):
        for family in ("ipv4", "ipv6"):
            for phase in ("create", "first_access", "reconnect", "adopt", "revoke"):
                key = case("isolation", family, phase)
                self.check_complete(key, BLOCK)
                self.reject_changes(key, BLOCK, control="unreachable", boundary="relaxed",
                                    restricted="detected_only", target="received")

    def test_no_mixing_or_duplicate_replacement(self):
        key = case("isolation")
        rows = records(key, BLOCK)
        for index, other in enumerate(("http_denial", "fixture_a", "instance_b", "ipv6", "adopt")):
            mixed = key[:index] + (other,) + key[index + 1:]
            for i, (_, name, result) in enumerate(rows):
                altered = rows[:i] + ((mixed, name, result),) + rows[i + 1:]
                self.assertFalse(matches_example(key, altered))
        self.assertFalse(matches_example(key, rows[:-1] + (rows[0],)))
        self.assertFalse(matches_example(key, rows + ((key, "target", "received"),)))

    def test_bad_shapes_and_unsupported_cases(self):
        key = case("isolation")
        rows = records(key, BLOCK)
        for bad in (None, (), key[:-1], case("other"), case("isolation", "none"),
                    case("isolation", "ipv4", "cleanup"), ([], *key[1:])):
            self.assertFalse(matches_example(bad, records(bad, BLOCK)))
        for bad in (None, (), (key, "target"), (key, [], "no_delivery"), (key, "target", False),
                    (key, "unrecognized", "no_delivery")):
            self.assertFalse(matches_example(key, rows[:-1] + (bad,)))
        self.assertFalse(matches_example(key, list(rows)))

    def test_resolver_outage(self):
        key = case("resolver_failure", "ipv6", "reconnect")
        self.check_complete(key, DNS)
        self.reject_changes(key, DNS, control="unavailable", resolver="healthy",
                            forwarding="observed", fallback="external")

    def test_entry_denial_and_credentials(self):
        for name in ("http_denial", "terminal_denial"):
            key = case(name, "ipv4", "revoke")
            self.check_complete(key, DENIED)
            self.reject_changes(key, DENIED, activation="active", lease_extension="renewed",
                                target="received", platform_credentials="leaked")
        key = case("http_authorized")
        self.check_complete(key, ALLOWED)
        self.reject_changes(key, ALLOWED, owner="other", ticket="expired", port="undeclared",
                            proxy="unready", cookie_origin="ambiguous", response_scope="expanded",
                            platform_credentials="leaked")
        revoked = case("http_authorized", "ipv4", "revoke")
        self.assertFalse(matches_example(revoked, records(revoked, ALLOWED)))

    def test_actual_identity_and_runtime(self):
        for runtime in ("gvisor", "kata"):
            key = case(runtime, "none", "create")
            sample = dict(approved_digest="digest_a", running_digest="digest_a",
                          selected_runtime=runtime, actual_runtime=runtime, fallback="none",
                          bootstrap="restricted", helper="restricted",
                          application_process="privileges_dropped", student_file_access="denied")
            self.check_complete(key, sample)
            self.reject_changes(key, sample, running_digest="digest_b", actual_runtime="runc",
                                fallback="observed", application_process="static_user_only",
                                student_file_access="granted", helper="unrestricted")
            swapped = dict(sample, approved_digest="digest_b", running_digest="digest_b")
            self.assertFalse(matches_example(key, records(key, swapped)))
            other = "kata" if runtime == "gvisor" else "gvisor"
            self.assertFalse(matches_example(case(other, "none", "create"), records(
                case(other, "none", "create"), sample)))

    def test_acceptance_is_not_cleanup(self):
        self.check_complete(RANGE, REAP)
        self.assertFalse(matches_example(RANGE, records(RANGE, dict(request="accepted"))))
        self.reject_changes(RANGE, REAP, admin="unauthorized", stopping_access="allowed",
                            stopping_renewal="extended", network="orphaned", network_reclaimed="no")
        stale = RANGE[:2] + ("instance_b",) + RANGE[3:]
        mixed = tuple((stale if signal == "container" else RANGE, signal, value)
                      for signal, value in REAP.items())
        self.assertFalse(matches_example(RANGE, mixed))

    def test_temporary_cleanup_does_not_reclaim_a_network(self):
        self.check_complete(TEMP, CLEAN)
        self.reject_changes(TEMP, CLEAN, network_reclaimed="yes", network="removed", range="destroyed")
        self.assertFalse(matches_example(TEMP, records(TEMP, REAP)))

    def test_no_return_before_visible_clean_terminal_state(self):
        for key, sample in ((RANGE, REAP), (TEMP, CLEAN)):
            self.reject_changes(key, sample, ownership="stale", container="present",
                                proxy_endpoint="present", ledger="orphaned", event="failed",
                                commit="unknown", slot_return="twice")
            rows = records(key, sample)
            self.assertFalse(matches_example(key, rows[:-2] + rows[-2:][::-1]))
            self.assertFalse(matches_example(key, rows + (rows[-1],)))

    def test_reap_cannot_be_accepted_after_destruction(self):
        late = [(RANGE, name, value) for name, value in REAP.items() if name != "request"]
        late.insert(-1, (RANGE, "request", "accepted"))
        self.assertFalse(matches_example(RANGE, tuple(late)))

    def test_terminal_commit_cannot_precede_cleanup(self):
        for key, sample in ((RANGE, REAP), (TEMP, CLEAN)):
            with self.subTest(case=key):
                early = [row for row in records(key, sample) if row[1] != "commit"]
                early.insert(list(sample).index("container"), (key, "commit", "visible"))
                self.assertFalse(matches_example(key, tuple(early)))

    def test_authorize_admin_before_target_check(self):
        rows = records(RANGE, REAP)
        self.assertEqual([row[1] for row in rows[:2]], ["admin", "ownership"])
        self.assertFalse(matches_example(RANGE, rows[:2][::-1] + rows[2:]))

    def test_independent_checks_can_change_order(self):
        for key, sample in ((RANGE, REAP), (TEMP, CLEAN)):
            for left, right in (("container", "network"), ("ledger", "event")):
                with self.subTest(case=key, swap=(left, right)):
                    rows = list(records(key, sample))
                    i, j = list(sample).index(left), list(sample).index(right)
                    rows[i], rows[j] = rows[j], rows[i]
                    self.assertTrue(matches_example(key, tuple(rows)))
