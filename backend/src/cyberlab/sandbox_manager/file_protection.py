"""§3.10.16: compare synthetic file declarations without accessing the filesystem."""

from dataclasses import dataclass
from enum import Enum

from .runtime import RuntimeBinding, _valid


@dataclass(frozen=True, slots=True, repr=False)
class DeclaredFile:
    flag_id: str
    path: str
    owner: str
    group: str
    mode: str


@dataclass(frozen=True, slots=True, repr=False)
class FilePlan:
    binding: RuntimeBinding
    kind: str
    entrypoint_user: str
    runtime_user: str
    player_user: str
    declared_count: int
    files: tuple[DeclaredFile, ...]


class FileCheck(Enum):
    REJECTED = "rejected"
    PENDING = "pending"


def _valid_file(entry: DeclaredFile) -> bool:
    if type(entry) is not DeclaredFile or type(entry.flag_id) is not str:
        return False
    name = entry.flag_id
    return (
        bool(name) and name.isprintable() and not any(char.isspace() for char in name)
        and name not in (".", "..") and "/" not in name and "\\" not in name and "flag{" not in name
        and type(entry.path) is str and entry.path == "/run/cyberlab/flags/" + name
        and type(entry.owner) is str and entry.owner == "root"
        and type(entry.group) is str and entry.group == "root"
        and type(entry.mode) is str and entry.mode == "0400"
    )


def _valid_plan(plan: FilePlan | None) -> bool:
    if (
        type(plan) is not FilePlan or not _valid(plan.binding) or plan.binding.sandbox_kind != "range"
        or type(plan.kind) is not str or plan.kind != "web_attack"
        or type(plan.runtime_user) is not str or plan.runtime_user != "app"
        or type(plan.player_user) is not str or plan.player_user != "player"
        or type(plan.files) is not tuple or type(plan.declared_count) is not int
        or plan.declared_count != len(plan.files)
        or type(plan.entrypoint_user) is not str or plan.entrypoint_user != ("root" if plan.files else "app")
    ):
        return False

    names: set[str] = set()
    paths: set[str] = set()
    for entry in plan.files:
        if not _valid_file(entry) or entry.flag_id in names or entry.path in paths:
            return False
        names.add(entry.flag_id)
        paths.add(entry.path)
    return True


def check_file_protection(origin: FilePlan | None, candidate: FilePlan | None) -> FileCheck:
    """A matching declaration cannot establish physical protection or authorize deployment."""
    try:
        if not _valid_plan(origin) or not _valid_plan(candidate):
            return FileCheck.REJECTED
        # Both plans now contain only validated exact types. Tuple order is significant.
        return FileCheck.PENDING if origin == candidate else FileCheck.REJECTED
    except Exception:  # noqa: BLE001 - §3.10.16 requires silent rejection of ordinary failures.
        return FileCheck.REJECTED
