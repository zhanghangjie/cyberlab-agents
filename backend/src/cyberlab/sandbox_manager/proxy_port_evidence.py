"""§3.10.15: compare synthetic proxy targets with the original declaration, without granting access."""

from dataclasses import dataclass
from enum import Enum

from .runtime import RuntimeBinding, _valid


@dataclass(frozen=True, slots=True, repr=False)
class DeclaredPort:
    name: str
    container_port: int
    protocol: str
    proxy: bool


@dataclass(frozen=True, slots=True, repr=False)
class ProxyOrigin:
    binding: RuntimeBinding
    container_id: str
    kind: str
    declared_count: int
    ports: tuple[DeclaredPort, ...]


@dataclass(frozen=True, slots=True, repr=False)
class ProxyTarget:
    binding: RuntimeBinding
    container_id: str
    port: int


class ProxyCheck(Enum):
    REJECTED = "rejected"
    PENDING = "pending"


def _container_id(value: str) -> bool:
    return (
        type(value) is str and bool(value) and value.isprintable()
        and not any(char.isspace() for char in value)
    )


def _port_number(value: int) -> bool:
    return type(value) is int and 1 <= value <= 65535


def _matches_ports(origin: ProxyOrigin, target_port: int) -> bool:
    if (
        type(origin.ports) is not tuple or type(origin.declared_count) is not int
        or origin.declared_count < 1 or origin.declared_count != len(origin.ports)
        or not _port_number(target_port)
    ):
        return False

    names: set[str] = set()
    numbers: set[int] = set()
    matched = False
    for entry in origin.ports:
        if (
            type(entry) is not DeclaredPort or type(entry.name) is not str
            or not _port_number(entry.container_port) or type(entry.proxy) is not bool
            or type(entry.protocol) is not str or entry.protocol != "tcp"
        ):
            return False
        if entry.name in names or entry.container_port in numbers:
            return False
        names.add(entry.name)
        numbers.add(entry.container_port)
        if entry.proxy:
            if matched or entry.container_port != target_port:
                return False
            matched = True
    return matched


def check_proxy_port(origin: ProxyOrigin | None, candidate: ProxyTarget | None) -> ProxyCheck:
    """Even an exact match is pending independent verification and cannot authorize forwarding."""
    try:
        if (
            type(origin) is not ProxyOrigin or type(candidate) is not ProxyTarget
            or type(origin.kind) is not str or origin.kind != "web_attack"
            or not _valid(origin.binding) or not _valid(candidate.binding)
            or origin.binding.sandbox_kind != "range" or origin.binding != candidate.binding
            or not _container_id(origin.container_id) or not _container_id(candidate.container_id)
            or origin.container_id != candidate.container_id
            or not _matches_ports(origin, candidate.port)
        ):
            return ProxyCheck.REJECTED
        return ProxyCheck.PENDING
    except Exception:  # noqa: BLE001 - §3.10.15 rejects all ordinary failures without exposing input.
        return ProxyCheck.REJECTED
