"""§3.10.18: check synthetic stage evidence without observing or authorizing a runtime."""

from dataclasses import dataclass
from enum import Enum
from typing import TypeGuard

from .proxy_port_evidence import _container_id
from .runtime import RuntimeBinding, _valid


@dataclass(frozen=True, slots=True, repr=False)
class IsolationOrigin:
    binding: RuntimeBinding
    container_id: str
    kind: str
    profile: str
    ipv4: str
    ipv6: str
    dns: str


@dataclass(frozen=True, slots=True, repr=False)
class IsolationSample:
    binding: RuntimeBinding
    container_id: str
    stage: str
    control: str
    observations: tuple[str, ...]


class IsolationCheck(Enum):
    REJECTED = "rejected"
    PENDING = "pending"


_DENIAL = ("served", "denied", "not_received")
_FILTERS = (
    "host", "gateway", "metadata", "link_local", "campus", "public", "private",
    "platform", "control_plane", "other_session", "extra_network",
)
_DNS = ("external", "forward", "alternate", "encrypted", "tunnel", "failover")


def _valid_origin(origin: IsolationOrigin | None) -> TypeGuard[IsolationOrigin]:
    if (
        type(origin) is not IsolationOrigin or not _valid(origin.binding)
        or not _container_id(origin.container_id)
        or type(origin.kind) is not str or type(origin.profile) is not str
        or type(origin.ipv4) is not str or type(origin.ipv6) is not str or type(origin.dns) is not str
    ):
        return False
    if origin.binding.sandbox_kind == "code_exec":
        return (
            origin.kind in ("web_attack", "log_analysis") and origin.profile == "exec"
            and origin.ipv4 == origin.ipv6 == "disabled" and origin.dns == "deny"
        )
    return (
        origin.kind == "web_attack" and origin.profile in ("bootstrap", "direct")
        and origin.ipv4 in ("filtered", "disabled") and origin.ipv6 in ("filtered", "disabled")
        and origin.dns in ("deny", "local")
    )


def _required(origin: IsolationOrigin) -> dict[tuple[str, str], tuple[str, ...]]:
    entry: dict[str, tuple[str, ...]]
    stages: tuple[str, ...]
    runtime: dict[str, tuple[str, ...]] = {
        "rootfs": ("read_only",),
        "tmp": ("limited",),
        "caps": ("none",),
        "privilege": ("no_new_privileges",),
        "docker_socket": ("isolated",),
        "secrets": ("no_env",),
    }
    if origin.profile == "exec":
        entry = {"uid": ("non_root",), "sequence": ("worker_started",)}
        runtime.update(worker=("non_root",), network=("none",))
        stages = ("create", "run", "revoke")
    else:
        stages = ("create", "first", "reconnect", "adopt", "revoke")
        runtime.update(
            app=("10001", "no_shell"),
            player=("10002", "outside_app_group", "no_sudo"),
            network=("session_internal", "proxy_only", "no_publish", "no_host", "no_transit"),
        )
        if origin.profile == "bootstrap":
            entry = {
                "uid": ("0",),
                "sequence": ("files_protected", "helper_started", "dropped", "app_started"),
            }
            runtime.update(
                files=("root:root:0700", "root:root:0400", "player_denied", "app_direct_denied"),
                helper=("root:root:0500", "root:app:0660", "peer_10001_only", "declared_only"),
                access=("app_served", "player_denied", "others_denied"),
                fallback=("unhealthy", "no_file", "no_env"),
            )
        else:
            entry = {"uid": ("10001",), "sequence": ("app_started",)}

    network: dict[str, tuple[str, ...]] = {f"dns.{name}": _DENIAL for name in _DNS}
    network["dns.local"] = _DENIAL if origin.dns == "deny" else ("approved_name", "controlled_path", "no_forward")
    for stack, mode in (("ipv4", origin.ipv4), ("ipv6", origin.ipv6)):
        if mode == "disabled":
            network[stack] = ("disabled_full_lifetime", "no_alternative")
        else:
            network.update({f"{stack}.{name}": _DENIAL for name in _FILTERS})

    required = {("entry", key): obs for key, obs in entry.items()}
    required.update({("runtime", key): obs for key, obs in runtime.items()})
    required.update({(stage, key): obs for stage in stages for key, obs in network.items()})
    return required


def check_isolation_evidence(
    origin: IsolationOrigin | None, samples: tuple[IsolationSample, ...],
) -> IsolationCheck:
    """Each required control must have exactly one observation for the same instance."""
    try:
        if not _valid_origin(origin) or type(samples) is not tuple:
            return IsolationCheck.REJECTED
        remaining = _required(origin)
        if len(samples) != len(remaining):
            return IsolationCheck.REJECTED
        for sample in samples:
            if (
                type(sample) is not IsolationSample
                or not _valid(sample.binding) or sample.binding != origin.binding
                or not _container_id(sample.container_id) or sample.container_id != origin.container_id
                or type(sample.stage) is not str or type(sample.control) is not str
                or type(sample.observations) is not tuple
            ):
                return IsolationCheck.REJECTED
            expected = remaining.pop((sample.stage, sample.control), None)
            if (
                expected is None or len(sample.observations) != len(expected)
                or any(type(value) is not str for value in sample.observations)
                or sample.observations != expected
            ):
                return IsolationCheck.REJECTED
        return IsolationCheck.PENDING
    except Exception:  # noqa: BLE001 - §3.10.18 rejects every ordinary failure without disclosing observations.
        return IsolationCheck.REJECTED
