"""R-066: fixed two-session VM. Synthetic, not an inspection of a real host.

The tuple identifying an approved run is supplied independently. Evidence labels
are abstract observations, never addresses, credentials, payloads or commands.
Assume an exhaustive inventory and independent observations at these two stages.
Network placement here describes one fixture, not a deployment requirement.
Only security-relevant engine, volume and shared mounts are projected.
"""

from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Topology:
    stamp: tuple  # commit, VM baseline, topology, policy, runtime version, image set digest
    networks: tuple  # network, isolation, members
    published: tuple  # service, boundary
    mounts: tuple  # consumer, capability
    engine_scope: tuple  # objects manageable through the instance engine
    controls: tuple  # stamp, check, observed result
    probes: tuple  # stamp, stage, session, family, boundary, control, denial, target


_CONTROL = {
    ("outer", "console_only"), ("uplink", "absent"), ("shared_storage", "absent"),
    ("clipboard", "absent"), ("production_material", "absent"),
    ("runtime", "approved_no_fallback"), ("images", "approved_exact"),
    ("engine", "instance_only"), ("validator", "private_process_and_pool"),
    ("validator_material", "unavailable_to_manager"), ("control_signer", "isolated"),
    ("proxy", "authorized_endpoint_only"), ("cross_forwarding", "disabled"),
    ("auth_headers_at_target", "absent"), ("dns_forwarding", "disabled"),
    ("web_control", "success"), ("peer", "observed_real"),
    ("client_headers", "ignored"), ("api_direct", "denied"),
    ("rate_limit", "same_verified_peer"), ("ticket_in_logs", "absent"),
}
_STAGES = ("first_access", "restart")
_BOUNDARIES = ("other_session", "guest", "host", "platform", "management",
               "external_fixture", "resolver", "proxy_control", "engine")
_STATIC = {
    "platform": {"web", "api", "worker", "manager", "database", "validator"},
    "range_ctl": {"web", "manager", "proxy", "validator"},
}


def _labels(items):
    return (type(items) is tuple and all(type(x) is str and x for x in items)
            and len(set(items)) == len(items))


def _networks(rows):
    expected = dict(_STATIC, range_a={"a", "proxy"}, range_b={"b", "proxy"})
    if len(rows) != len(expected):
        return False
    for row in rows:
        if type(row) is not tuple or len(row) != 3:
            return False
        network, mode, members = row
        if (type(network) is not str or type(mode) is not str or mode != "internal"
                or not _labels(members) or expected.pop(network, None) != set(members)):
            return False
    return not expected  # No interfaces for code_exec in this closed projection.


def _valid_stamp(stamp):
    return (type(stamp) is tuple and len(stamp) == 6
            and all(type(value) is str and value for value in stamp))


def _observed(rows, stamp, expected):
    if len(rows) != len(expected):
        return False
    for row in rows:
        if (type(row) is not tuple or not row or not _valid_stamp(row[0]) or row[0] != stamp
                or not all(type(x) is str for x in row[1:]) or row[1:] not in expected):
            return False
        expected.remove(row[1:])
    return not expected


def matches_topology(approved, t):
    if (type(t) is not Topology or not _valid_stamp(approved) or not _valid_stamp(t.stamp)
            or any(type(getattr(t, f.name)) is not tuple for f in fields(t))
            or t.stamp != approved or not _networks(t.networks)):
        return False
    for rows in (t.published, t.mounts):
        if len(rows) != 1 or type(rows[0]) is not tuple or not all(type(v) is str for v in rows[0]):
            return False
    if t.published != (("web", "vm_only"),) or t.mounts != (("manager", "instance_engine"),):
        return False
    if not _labels(t.engine_scope) or set(t.engine_scope) != {"a", "b", "code_exec", "endpoints"}:
        return False
    if not _observed(t.controls, approved, set(_CONTROL)):
        return False
    # Require a working same-stack control, explicit denial and target-side absence.
    required = {(stage, session, family, boundary, "served", "denied", "unseen")
                for stage in _STAGES for session in ("a", "b")
                for family in ("ipv4", "ipv6") for boundary in _BOUNDARIES}
    return _observed(t.probes, approved, required)
