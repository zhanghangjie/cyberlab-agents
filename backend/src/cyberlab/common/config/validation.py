"""Exact JSON, per-key and final-state validation for phase2 §5.13.1."""
import json
from collections.abc import Iterable, Mapping
from decimal import Decimal, DecimalException, Inexact, localcontext
from pathlib import Path


class InvalidRequest(ValueError):
    """Malformed JSON or envelope (400)."""


class InvalidConfig(ValueError):
    """Invalid configuration value (422)."""


class _Pairs(list):
    """Preserve duplicate members and distinguish JSON objects from arrays."""


def _require(condition: bool) -> None:
    if not condition:
        raise InvalidConfig("Invalid configuration value")


def _decode(raw: bytes) -> _Pairs:
    def reject_constant(_):
        raise InvalidRequest()

    try:
        root = json.loads(raw, object_pairs_hook=_Pairs, parse_float=Decimal, parse_constant=reject_constant)
    except (ValueError, DecimalException, RecursionError):
        raise InvalidRequest("Invalid JSON") from None
    if not isinstance(root, _Pairs) or len(dict(root)) != len(root):
        raise InvalidRequest("Invalid request object")
    return root


def parse_body(raw: bytes, fields: set[str]) -> dict:
    def unpack(value):
        if isinstance(value, _Pairs):
            _require(len(dict(value)) == len(value))
            return {key: unpack(item) for key, item in value}
        if isinstance(value, list):
            return [unpack(item) for item in value]
        return value

    root = _decode(raw)
    if dict(root).keys() != fields:
        raise InvalidRequest("Invalid request fields")
    try:
        return unpack(root)
    except RecursionError:
        raise InvalidConfig("Invalid nesting") from None


_INT = {
    "evaluation.min_available_components": (2, 3), "elo.k_factor": (1, 128),
    "scenario.default_difficulty_elo": (0, 3000), "session.max_active_per_student": (1, 100),
    "sandbox.start_timeout_seconds": (1, 600), "sandbox.lease_ttl_seconds": (60, 14400),
    "sandbox.lease_max_seconds": (60, 14400), "sandbox.heartbeat_grace_seconds": (31, 3600),
    "sandbox.reconcile_interval_seconds": (1, 600), "quota.max_range_per_student": (1, 100),
    "quota.max_code_exec_per_student": (1, 100), "quota.max_host_sandboxes": (1, 1000),
    "llm.token_budget_per_session": (1, 1000000), "auth.jwt_expires_seconds": (60, 28800),
    "auth.password_min_length": (8, 128), "tutor.hint_cooldown_seconds": (1, 3600),
    "tutor.hint_max_level": (1, 3), "tutor.recent_messages": (1, 100), "terminal.ticket_ttl_seconds": (1, 60),
    "range.cookie_ttl_seconds": (1, 1800), "range.body_limit_bytes": (1, 10485760),
    "range.upstream_timeout_seconds": (1, 30), "grading.deadline_days": (1, 365), "csv.import_max_rows": (1, 500),
    "rate_limit.window_seconds": (60, 60), "rate_limit.login_per_minute": (1, 5),
    "rate_limit.flag_per_minute": (1, 10), "rate_limit.tutor_per_minute": (1, 20), "rate_limit.code_per_minute": (1, 5),
}
_WEIGHTS = {"evaluation.web_weights": ("flag", "alignment", "engagement"),
            "evaluation.log_weights": ("suspicious_source", "timeline", "remediation")}
_ALIASES = Path("/app/config/model_aliases.json")
_LEASE = ("sandbox.heartbeat_grace_seconds", "sandbox.lease_ttl_seconds", "sandbox.lease_max_seconds")
_QUOTA = ("quota.max_range_per_student", "quota.max_code_exec_per_student", "quota.max_host_sandboxes")


def _integer(value, low, high):
    _require(type(value) is int and low <= value <= high)


def _number(value, low=0, high=1, places=None) -> Decimal:
    _require(type(value) in (int, float, Decimal))
    number = Decimal(str(value))
    _require(number.is_finite() and low <= number <= high)
    if places is not None:
        _require(number == number.quantize(Decimal(1).scaleb(-places)))
    return number


def _fields(value, *keys):
    _require(isinstance(value, dict) and value.keys() == set(keys))
    return (value[key] for key in keys)


def _check_aliases(names, aliases):
    if aliases is None:
        try:
            aliases = dict(_decode(_ALIASES.read_bytes()))
        except (OSError, InvalidRequest):
            raise InvalidConfig("Model aliases unavailable") from None
    _require(isinstance(aliases, Mapping) and set(names) <= aliases.keys() <= {"flash", "pro"})
    _require(all(isinstance(model, str) and model.strip() for model in aliases.values()))


def validate_value(key: str, value, *, history: bool = False, aliases: Mapping[str, str] | None = None) -> None:
    if key in _INT:
        _integer(value, *_INT[key])
    elif key in _WEIGHTS:
        parts = [_number(v, places=4) for v in _fields(value, *_WEIGHTS[key])]
        _require(min(parts) > 0 and sum(parts) == 1)
    elif key == "evaluation.engagement":
        a, b, x, y, bonus, credit = _fields(value, "artifact_weight", "dialogue_weight", "artifact_target",
                                             "dialogue_target", "artifact_bonus", "executed_credit")
        _integer(x, 1, 1000)
        _integer(y, 1, 1000)
        _require(_number(bonus) <= _number(credit))
        a, b = _number(a), _number(b)
        with localcontext() as ctx:
            ctx.prec = max(len(a.as_tuple().digits), len(b.as_tuple().digits)) + 1
            ctx.traps[Inexact] = True
            try:
                _require(a + b == 1)
            except DecimalException:
                raise InvalidConfig("Invalid weight sum") from None
    elif key == "evaluation.process_penalty":
        mask, block, cap = _fields(value, "mask_weight", "block_weight", "cap")
        for item in (mask, block, cap):
            _integer(item, 0, 100)
        _require(mask <= block <= cap)
    elif key == "evaluation.log_match":
        _integer(*_fields(value, "timeline_tolerance_seconds"), 0, 3600)
    elif key == "elo.hint_multiplier":
        _require(_number(value) > 0)
    elif key == "elo.initial":
        _number(value, high=3000, places=2)
    elif key == "elo.level_thresholds":
        _require(type(value) is list and len(value) == 4)
        for item in value:
            _integer(item, 0, 3000)
        _require(all(a < b for a, b in zip(value, value[1:])))
    elif key == "sandbox.default_limits":
        cpu, memory, pids = _fields(value, "cpu_cores", "memory_mb", "pids_limit")
        _number(cpu, Decimal("0.1"), 16)
        _integer(memory, 64, 65536)
        _integer(pids, 16, 4096)
    elif key == "llm.soft_threshold_ratio":
        _require(0 < _number(value) < 1)
    elif key == "llm.circuit_breaker":
        failures, window = _fields(value, "failures", "window_seconds")
        _integer(failures, 1, 100)
        _integer(window, 1, 3600)
    elif key == "llm.tier_map":
        names = tuple(_fields(value, "fast", "standard", "strong"))
        _require(all(name in ("flash", "pro") for name in names))
        if not history:
            _check_aliases(names, aliases)
    else:
        raise InvalidConfig("Unknown key")


def related_keys(keys: Iterable[str]) -> set[str]:
    result = set(keys)
    for group in (_LEASE, _QUOTA):
        if result.intersection(group):
            result.update(group)
    return result


def validate_changes(values: Mapping, *, aliases: Mapping[str, str] | None = None) -> None:
    """Check the final values for the locked keys, including their dependencies."""
    _require(related_keys(values) == values.keys())
    for key, value in values.items():
        validate_value(key, value, aliases=aliases)
    if _LEASE[0] in values:
        grace, ttl, maximum = map(values.get, _LEASE)
        _require(grace <= ttl <= maximum)
    if _QUOTA[0] in values:
        per_range, per_code, host = map(values.get, _QUOTA)
        _require(max(per_range, per_code) <= host)
