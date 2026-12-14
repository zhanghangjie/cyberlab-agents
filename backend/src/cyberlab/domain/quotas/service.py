"""US-018: lossless mapping between the 11 API fields and nine stored settings."""
from cyberlab.common.db.repositories.system_config import Entry

_SCALARS = {
    "max_range_per_student": "quota.max_range_per_student",
    "max_code_exec_per_student": "quota.max_code_exec_per_student",
    "max_host_sandboxes": "quota.max_host_sandboxes",
    "max_active_sessions_per_student": "session.max_active_per_student",
    "lease_ttl_seconds": "sandbox.lease_ttl_seconds",
    "lease_max_seconds": "sandbox.lease_max_seconds",
    "start_timeout_seconds": "sandbox.start_timeout_seconds",
    "heartbeat_grace_seconds": "sandbox.heartbeat_grace_seconds",
}
_LIMITS = "sandbox.default_limits"
_RESOURCES = ("cpu_cores", "memory_mb", "pids_limit")
KEYS = {*_SCALARS.values(), _LIMITS}


def to_settings(body: dict) -> dict:
    settings = {key: body[field] for field, key in _SCALARS.items()}
    settings[_LIMITS] = {field: body[field] for field in _RESOURCES}
    return settings


def from_settings(rows: dict[str, Entry]) -> dict:
    return {field: rows[key].value for field, key in _SCALARS.items()} | rows[_LIMITS].value
