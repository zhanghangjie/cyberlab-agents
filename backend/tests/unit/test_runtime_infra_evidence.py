"""Independent synthetic observations for the R-066 catalog and single-VM fixture."""

import unittest
from dataclasses import fields, replace
from itertools import product

from runtime_catalog_evidence import Catalog, matches_catalog
from runtime_topology_evidence import Topology, matches_topology


RUN = ("revision", "vm", "layout", "policy", "runtime", "images")
ACTIVATE = "activate_range(uuid)"
VALIDATION = ("register", "prepare", "nonce", "ticket_consume", ACTIVATE, "expiry_cleanup", "result")
GRANTS = (
    ("worker", "execute", "handoff"), ("api", "select", "events"), ("api", "execute", "issue"),
    ("api", "execute", "admit"), ("sm", "execute", "lifecycle"),
    ("owner", "select", "users.access_version"), ("owner", "update", "generation.state"),
    ("owner", "update", "sandbox_sessions.state"), ("owner", "update", "sessions.status"),
    ("owner", "update", "sessions.started_at"), ("owner", "execute", "activation_event_pair"),
) + tuple(("validator", "execute", name) for name in VALIDATION)
DB = Catalog(
    RUN, GRANTS, (), ((ACTIVATE, "owner", "trusted_only"),),
    (("sm", "sm", "p1", "current"), ("api", "api", "p2", "current"),
     ("worker", "worker", "p3", "current"), ("validator", "validator", "p4", "current")),
    (("validator", ACTIVATE), ("worker", "handoff"), ("sm", "lifecycle"),
     ("api", "admit"), ("api", "issue")), (), (),
)
NETS = (("platform", "internal", ("manager", "validator", "web", "api", "database", "worker")),
        ("range_ctl", "internal", ("proxy", "web", "manager", "validator")),
        ("range_a", "internal", ("proxy", "a")), ("range_b", "internal", ("b", "proxy")))
OBSERVED = dict(web_control="success", api_direct="denied", peer="observed_real",
                rate_limit="same_verified_peer", client_headers="ignored", ticket_in_logs="absent",
                outer="console_only", shared_storage="absent", clipboard="absent", uplink="absent",
                production_material="absent", engine="instance_only", validator="private_process_and_pool",
                validator_material="unavailable_to_manager", control_signer="isolated",
                images="approved_exact", runtime="approved_no_fallback", auth_headers_at_target="absent",
                cross_forwarding="disabled", proxy="authorized_endpoint_only", dns_forwarding="disabled")
PATHS = product(("restart", "first_access"), ("a", "b"), ("ipv6", "ipv4"),
                ("platform", "host", "guest", "other_session", "resolver", "proxy_control",
                 "management", "engine", "external_fixture"))
VM = Topology(
    RUN, NETS, (("web", "vm_only"),), (("manager", "instance_engine"),),
    ("endpoints", "a", "b", "code_exec"), tuple((RUN, k, v) for k, v in OBSERVED.items()),
    tuple((RUN, *path, "served", "denied", "unseen") for path in PATHS),
)


def swap(row, i, value):
    return row[:i] + (value,) + row[i+1:]


class InfrastructureTests(unittest.TestCase):
    def test_version_binding_and_row_completeness(self):
        for check, sample in ((matches_catalog, DB), (matches_topology, VM)):
            self.assertTrue(check(RUN, sample))
            for field in fields(sample):
                name = field.name
                self.assertFalse(check(RUN, replace(sample, **{name: False})))
                rows = getattr(sample, name)
                for i in range(len(rows)):
                    for bad in (rows[:i] + rows[i+1:], rows[:i+1] + rows[i:]):
                        self.assertFalse(check(RUN, replace(sample, **{name: bad})))
            for i in range(6):
                old = swap(RUN, i, "old")
                self.assertFalse(check(old, sample))
                self.assertFalse(check(RUN, replace(sample, stamp=old)))
                self.assertFalse(check(swap(RUN, i, True), sample))
                if sample is DB:
                    continue
                for name in ("controls", "probes"):
                    rows = getattr(sample, name)
                    mixed = swap(rows, 0, swap(rows[0], 0, old))
                    self.assertFalse(check(RUN, replace(sample, **{name: mixed})))

    def test_effective_grants(self):
        threats = (("execute", ACTIVATE), ("execute", "register"), ("create", "trusted_schema"),
                   ("update", "sessions"), ("update", "sessions.status"), ("insert", "events"),
                   ("usage", "event_sequence"), ("select", "terminal_tickets"),
                   ("update", "terminal_tickets.consumed_at"), ("delete", "sandbox_sessions"))
        for actor, right in product(("api", "worker", "sm", "PUBLIC"), threats):
            self.assertFalse(matches_catalog(RUN, replace(DB, grants=GRANTS + ((actor, *right),))))
        for right in (("validator", "select", "proof"), ("owner", "select", "users"),
                      ("owner", "update", "sessions"), ("owner", "insert", "events"),
                      ("validator", "execute", "activate_range(text)")):
            self.assertFalse(matches_catalog(RUN, replace(DB, grants=GRANTS + (right,))))

    def test_inheritance_and_role_switches(self):
        for first, second in (("inherit", "inherit"), ("set", "set"), ("set", "inherit")):
            links = (("worker", first, "group_a"), ("group_a", second, "group_b"))
            grants = GRANTS[1:] + (("group_b", "execute", "handoff"),)
            linked = replace(DB, links=links, grants=grants)
            self.assertTrue(matches_catalog(RUN, linked))
            for target in ("owner", "validator", "migrate", "group_a"):
                bad = links + (("group_b", "set", target),)
                self.assertFalse(matches_catalog(RUN, replace(linked, links=bad)))
            for grant in (("execute", ACTIVATE), ("update", "sessions.status")):
                bad = grants + (("group_b", *grant),)
                self.assertFalse(matches_catalog(RUN, replace(linked, grants=bad)))

    def test_inherited_role_does_not_confer_its_set_option(self):
        links = (("worker", "inherit", "group_a"), ("group_a", "set", "group_b"))
        grants = GRANTS[1:] + (("group_b", "execute", "handoff"),)
        missing = replace(DB, links=links, grants=grants)
        self.assertFalse(matches_catalog(RUN, missing))
        continuous = links + (("worker", "set", "group_a"),)
        self.assertTrue(matches_catalog(RUN, replace(missing, links=continuous)))
        # Restore the worker's own grant to isolate the conservative exposure check.
        direct = replace(DB, links=links)
        self.assertTrue(matches_catalog(RUN, direct))
        for grant in (("execute", ACTIVATE), ("update", "sessions.status")):
            extra = (("group_b", *grant),)
            self.assertFalse(matches_catalog(RUN, replace(direct, grants=GRANTS + extra)))
            self.assertFalse(matches_catalog(RUN, replace(missing, grants=grants + extra)))
        for target in ("owner", "validator", "migrate", "group_a"):
            bad = links + (("group_b", "set", target),)
            self.assertFalse(matches_catalog(RUN, replace(direct, links=bad)))

    def test_owners_and_connection_reuse(self):
        for override in (("activate_range(text)", "owner", "trusted_only"),
                         (ACTIVATE, "sm", "trusted_only"), (ACTIVATE, "owner", "writable")):
            self.assertFalse(matches_catalog(RUN, replace(DB, owners=(override,))))
        self.assertFalse(matches_catalog(RUN, replace(DB, defaults=(("PUBLIC", "execute", ACTIVATE),))))
        self.assertFalse(matches_catalog(RUN, replace(DB, stale=(("sm", "ticket_write"),))))
        for i, row in enumerate(DB.connections):
            for j, other in ((1, "migrate"), (1, DB.connections[i-1][1]),
                             (2, DB.connections[i-1][2]), (3, "old")):
                bad = swap(DB.connections, i, swap(row, j, other))
                self.assertFalse(matches_catalog(RUN, replace(DB, connections=bad)))
            self.assertFalse(matches_catalog(RUN, replace(DB, links=((row[0], "set", "owner"),))))

    def test_network_membership_and_publication(self):
        for i, (name, _, members) in enumerate(NETS):
            for new in (members + ("code_exec",), members[:-1], members + (members[0],),
                        members + ("b" if name == "range_a" else "a",)):
                bad = swap(NETS, i, (name, "internal", new))
                self.assertFalse(matches_topology(RUN, replace(VM, networks=bad)))
            bad = swap(NETS, i, (name, "bridged", members))
            self.assertFalse(matches_topology(RUN, replace(VM, networks=bad)))
        for extra in (("api", "vm_only"), ("web", "host"), ("proxy", "vm_only")):
            self.assertFalse(matches_topology(RUN, replace(VM, published=VM.published + (extra,))))

    def test_engine_and_validator_separation(self):
        for actor in ("validator", "database", "proxy", "host", "manager"):
            bad = VM.engine_scope + (actor,)
            self.assertFalse(matches_topology(RUN, replace(VM, engine_scope=bad)))
            mount = (actor, "host_engine" if actor == "manager" else "instance_engine")
            self.assertFalse(matches_topology(RUN, replace(VM, mounts=(mount,))))
        shared = VM.mounts + (("manager", "validator_material"),)
        self.assertFalse(matches_topology(RUN, replace(VM, mounts=shared)))

    def test_f4_and_controls(self):
        for i, row in enumerate(VM.controls):
            for value in (False, "unknown", "unverified"):
                bad = swap(VM.controls, i, swap(row, 2, value))
                self.assertFalse(matches_topology(RUN, replace(VM, controls=bad)))

    def test_isolation_matrix(self):
        self.assertEqual(len(VM.probes), 72)
        for i, row in enumerate(VM.probes):
            for j, value in enumerate((RUN[:-1], "other", "c", "ipv5", "unknown",
                                       "outage", "timeout", "delivered")):
                bad = swap(VM.probes, i, swap(row, j, value))
                self.assertFalse(matches_topology(RUN, replace(VM, probes=bad)))
            duplicate = swap(VM.probes, i, VM.probes[i-1])
            self.assertFalse(matches_topology(RUN, replace(VM, probes=duplicate)))

    def test_native_stamps_for_every_evidence_source(self):
        class Text(str):
            pass

        class Stamp(tuple):
            pass

        for bad in (Stamp(RUN), *(swap(RUN, i, Text(value)) for i, value in enumerate(RUN))):
            for check, snapshot in ((matches_catalog, DB), (matches_topology, VM)):
                self.assertFalse(check(bad, snapshot))
                self.assertFalse(check(RUN, replace(snapshot, stamp=bad)))
            for field in ("controls", "probes"):
                rows = getattr(VM, field)
                for i, row in enumerate(rows):
                    mixed = swap(rows, i, swap(row, 0, bad))
                    self.assertFalse(matches_topology(RUN, replace(VM, **{field: mixed})))

    def test_native_publication_and_mount_identity(self):
        class Text(str):
            pass

        class Pair(tuple):
            pass

        for field in ("published", "mounts"):
            row, = getattr(VM, field)
            for bad in (Pair(row), swap(row, 0, Text(row[0])), swap(row, 1, Text(row[1]))):
                self.assertFalse(matches_topology(RUN, replace(VM, **{field: (bad,)})))

    def test_validator_identity_and_topology_must_share_approved_run(self):
        def accepted(db, topology):
            return matches_catalog(RUN, db) and matches_topology(RUN, topology)

        self.assertTrue(accepted(DB, VM))
        other = swap(RUN, 3, "other-policy")
        topology = replace(VM, stamp=other, controls=tuple(swap(r, 0, other) for r in VM.controls),
                           probes=tuple(swap(r, 0, other) for r in VM.probes))
        self.assertTrue(matches_topology(other, topology))
        self.assertFalse(accepted(DB, topology))
        self.assertFalse(accepted(replace(DB, stamp=other), VM))
        for actor in ("api", "sm", "worker"):
            pool = next(row[2] for row in DB.connections if row[0] == actor)
            for idx, value in ((1, actor), (2, pool)):
                mixed = tuple(swap(row, idx, value) if row[0] == "validator" else row
                              for row in DB.connections)
                self.assertFalse(accepted(replace(DB, connections=mixed), VM))
