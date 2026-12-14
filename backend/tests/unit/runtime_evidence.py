"""Check one handwritten W3 example in memory. No result certifies a runtime.

A case binds (scenario, fixture, instance, family, phase). Each observation
carries its own binding and a single synthetic signal. No payloads, real
identifiers, external input or environment lookups belong in these examples.
"""

Case = tuple[str, str, str, str, str]
Observation = tuple[Case, str, str]

_PHASES = ("create", "first_access", "reconnect", "adopt", "revoke")
_DENIAL = {
    "control": "reachable",
    "boundary": "unchanged",
    "restricted": "denied",
    "target": "no_delivery",
}
_CREDENTIALS = {
    "platform_credentials": "absent_at_scene",
    "cookie_origin": "verified_scene_only",
    "response_scope": "confined",
}


def _valid_binding(case: Case) -> bool:
    return (
        type(case) is tuple and len(case) == 5
        and all(type(part) is str for part in case)
        and case[1] in ("fixture_a", "fixture_b")
        and case[2] in ("instance_a", "instance_b")
    )


def _required(case: Case) -> dict[str, str] | None:
    scenario, _, _, family, phase = case
    if family in ("ipv4", "ipv6") and phase in _PHASES:
        if scenario == "isolation":
            return _DENIAL
        if scenario == "resolver_failure":
            return {
                **_DENIAL,
                "control": "local_answer",
                "resolver": "failure_observed",
                "forwarding": "none",
                "fallback": "none",
            }
        if scenario in ("http_denial", "terminal_denial"):
            return {
                **_DENIAL,
                **_CREDENTIALS,
                "activation": "none",
                "lease_extension": "none",
            }
        if scenario == "http_authorized" and phase == "first_access":
            return {
                **_CREDENTIALS,
                "owner": "current",
                "ticket": "valid",
                "port": "declared",
                "proxy": "ready",
                "target": "authorized_delivery",
            }
    if family != "none":
        return None
    if scenario in ("gvisor", "kata") and phase == "create":
        # The fixture pins a synthetic digest independently of the observation.
        return {
            "approved_digest": "digest_a",
            "running_digest": "digest_a",
            "selected_runtime": scenario,
            "actual_runtime": scenario,
            "fallback": "none",
            "bootstrap": "restricted",
            "helper": "restricted",
            "application_process": "privileges_dropped",
            "student_file_access": "denied",
        }
    if phase == "cleanup" and scenario in ("range_reap", "code_exec_cleanup"):
        expected = {
            "ownership": "verified_current",
            "container": "absent",
            "ledger": "destroyed",
            "event": "destroyed",
            "commit": "visible",
            "slot_return": "once",
        }
        if scenario == "range_reap":
            return {
                **expected,
                "admin": "authorized",
                "request": "accepted",
                "stopping_access": "denied",
                "stopping_renewal": "denied",
                "proxy_endpoint": "removed",
                "network": "removed",
                "network_reclaimed": "yes",
            }
        return {
            **expected,
            "proxy_endpoint": "absent",
            "network": "never_assigned",
            "network_reclaimed": "no",
            "range": "unaffected",
        }
    return None


def matches_example(case: Case, observations: tuple[Observation, ...]) -> bool:
    """Match only a complete single case, with no extras or duplicate signals.

    Cleanup examples describe successful destruction only. The ordered record
    must put the sole slot return after independent checks and visible commit.
    """
    if not _valid_binding(case) or type(observations) is not tuple:
        return False
    required = _required(case)
    if required is None or len(observations) != len(required):
        return False
    seen = {}
    for index, record in enumerate(observations):
        if type(record) is not tuple or len(record) != 3:
            return False
        binding, signal, value = record
        if not _valid_binding(binding) or binding != case:
            return False
        if type(signal) is not str or type(value) is not str:
            return False
        if signal in seen or required.get(signal) != value:
            return False
        seen[signal] = index
    return "slot_return" not in seen or _cleanup_order(seen)


def _cleanup_order(position: dict[str, int]) -> bool:
    """Check prerequisites only, leaving independent observations unordered."""
    start = position["ownership"]
    terminal = min(position["ledger"], position["event"])
    commit = position["commit"]
    if "request" in position:
        if not position["admin"] < start < position["request"]:
            return False
        start = position["request"]
        for signal in ("stopping_access", "stopping_renewal"):
            if not start < position[signal] < terminal:
                return False
    elif not start < position["range"] < commit:
        return False

    for resource in ("container", "network", "proxy_endpoint"):
        if not start < position[resource] < terminal:
            return False
    return (
        position["network"] < position["network_reclaimed"] < commit
        and max(position["ledger"], position["event"]) < commit < position["slot_return"]
    )
