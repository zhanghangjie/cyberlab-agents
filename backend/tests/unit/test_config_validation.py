"""Configuration validation against independent migration seeds and boundary examples."""
from decimal import Decimal

import pytest
from test_config_service import _seeds

from cyberlab.common.config import validation as v

SEEDS = _seeds()
ALIASES = {"flash": "example-a", "pro": "example-b"}


@pytest.mark.parametrize("key", sorted(SEEDS))
def test_every_seed_and_wrong_types(key):
    assert len(SEEDS) == 41
    v.validate_value(key, SEEDS[key], aliases=ALIASES)
    for invalid in (True, None, "1", {}, [], -1):
        with pytest.raises(v.InvalidConfig):
            v.validate_value(key, invalid, aliases=ALIASES)


@pytest.mark.parametrize("key,bounds", v._INT.items())
def test_integer_boundaries(key, bounds):
    low, high = bounds
    for valid in bounds:
        v.validate_value(key, valid)
    for invalid in (low - 1, high + 1, float(low), Decimal(low)):
        with pytest.raises(v.InvalidConfig):
            v.validate_value(key, invalid)


@pytest.mark.parametrize("key,valid,invalid", [
    ("evaluation.web_weights", dict(flag=.0001, alignment=.9998, engagement=.0001), dict(flag=.00001)),
    ("evaluation.log_weights", dict(timeline=.3333), dict(remediation=.3333)),
    ("evaluation.engagement", dict(artifact_target=1000), dict(artifact_bonus=1, executed_credit=.9)),
    ("evaluation.engagement", dict(artifact_weight=1, dialogue_weight=0), dict(artifact_weight=Decimal("0.5" + "0"*32 + "1"))),
    ("evaluation.process_penalty", dict(cap=100), dict(mask_weight=6)),
    ("evaluation.log_match", dict(timeline_tolerance_seconds=0), dict(timeline_tolerance_seconds=3601)),
    ("elo.level_thresholds", [0, 1, 2, 3000], [0, 1, 1, 3000]),
    ("elo.initial", 3000, Decimal("1.001")), ("elo.hint_multiplier", 1, 0),
    ("sandbox.default_limits", dict(cpu_cores=.1, memory_mb=64, pids_limit=16), dict(memory_mb=65537)),
    ("llm.soft_threshold_ratio", .1, 1), ("llm.soft_threshold_ratio", .5, float("inf")),
    ("llm.circuit_breaker", dict(failures=100, window_seconds=3600), dict(failures=0)),
    ("llm.tier_map", dict(fast="pro"), dict(strong="unknown")),
])
def test_special_values(key, valid, invalid):
    if isinstance(valid, dict):
        valid, invalid = SEEDS[key] | valid, SEEDS[key] | invalid
    v.validate_value(key, valid, aliases=ALIASES)
    with pytest.raises(v.InvalidConfig):
        v.validate_value(key, invalid, aliases=ALIASES)


def test_related_keys():
    v.validate_changes(SEEDS, aliases=ALIASES)
    for group in (v._LEASE, v._QUOTA):
        assert v.related_keys([group[1]]) == set(group)
        for values in ((80, 80, 80), (81, 80, 80), (80, 81, 80)):
            state = dict(zip(group, values, strict=True))
            if values[0] == values[1]:
                v.validate_changes(state)
            else:
                with pytest.raises(v.InvalidConfig):
                    v.validate_changes(state)


def test_request_shape_and_decimal_precision():
    for raw in (b'{"v":1,"v":2}', b'{}', b'{"v":1,"x":2}', b'[]', b'{', b'{"v":NaN}'):
        with pytest.raises(v.InvalidRequest):
            v.parse_body(raw, {"v"})
    with pytest.raises(v.InvalidConfig):
        v.parse_body(b'{"v":[{"x":1,"x":2}]}', {"v"})
    assert v.parse_body(b'{"v":0.10000000000000001}', {"v"})["v"] == Decimal("0.10000000000000001")


def test_alias_file_missing_does_not_block_history_or_unrelated_keys(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "_ALIASES", tmp_path / "missing")
    v.validate_value("llm.tier_map", SEEDS["llm.tier_map"], history=True)
    v.validate_changes({"elo.k_factor": 32})
    with pytest.raises(v.InvalidConfig):
        v.validate_value("llm.tier_map", SEEDS["llm.tier_map"])
