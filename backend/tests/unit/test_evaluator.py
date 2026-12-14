from copy import deepcopy

import pytest

from cyberlab.agents.evaluator import score_log

CONFIG = {
    "evaluation.log_weights": {"suspicious_source": 0.5, "timeline": 0.3, "remediation": 0.2},
    "evaluation.log_match": {"timeline_tolerance_seconds": 60},
    "evaluation.min_available_components": 2,
}
IP = "192.0.2.1"


def event(clock, source=IP, name="visit"):
    return dict(source_ip=source, event_type=name, occurred_at="2026-03-01T" + clock)


def test_normalization_ties_boundaries_and_wildcard():
    truth = dict(suspicious_sources=[dict(source_ip=IP)],
                 timeline_truth=[event("00:02:00Z"), event("00:04:00Z")],
                 expected_remediation=[dict(action_code="A"), dict(action_code="A", target="x")])
    items = dict(suspicious_sources=[dict(source_ip=x) for x in (IP, "::ffff:" + IP, "bad", "bad", "x%1")],
                 timeline=[event("01:03:00+01:00"), event("00:01:00Z"),
                           event("00:04:00Z", name="Visit"), event("00:04:00Z", source="bad")],
                 remediation=[dict(action_code="A", target=x) for x in ("x", "y")])
    result = score_log(truth, items, CONFIG)
    source, timeline, action = result.components
    assert (source.tp, source.fp, source.fn, source.f1) == (1, 2, 0, 0.5)
    assert (timeline.matched, action.matched, result.practical_score) == (1, 2, 60)
    items["timeline"].reverse()
    assert score_log(truth, items, CONFIG).practical_score == 75
    items["remediation"].pop()
    assert score_log(truth, items, CONFIG).components[2].matched == 1
    config = deepcopy(CONFIG)
    config["evaluation.log_match"]["timeline_tolerance_seconds"] = 59
    assert score_log(truth, items, config).components[1].matched == 0
    assert IP not in result.model_dump_json()


def test_unavailable_and_minimum():
    empty = dict(suspicious_sources=[], timeline=[], remediation=[])
    truth = dict(suspicious_sources=[], timeline_truth=[], expected_remediation=[dict(action_code="A")])
    result = score_log(truth, empty, CONFIG)
    assert result.practical_score == 0 and result.missing_items == ["timeline"]
    assert result.available_weight_sum == 0.7
    assert score_log(truth, empty, CONFIG | {"evaluation.min_available_components": 3}).practical_score is None
    missing = score_log(truth, None, CONFIG)
    assert missing.practical_score is None and missing.missing_items == ["submission"]
    assert not missing.available_weight_sum and not any(x.available for x in missing.components)
    assert score_log({}, empty, CONFIG).practical_score is None


@pytest.mark.parametrize("bad", ["bad", IP + "%1", 123])
def test_invalid_source_never_echoes_input(bad):
    with pytest.raises(ValueError, match="^Invalid assessment input$") as caught:
        score_log(dict(suspicious_sources=[dict(source_ip=bad)]), None, CONFIG)
    assert caught.value.__context__ is None


@pytest.mark.parametrize("weights", [{}, {"suspicious_source": 0, "timeline": 0.4, "remediation": 0.6},
                                      {"suspicious_source": 0.2, "timeline": 0.3, "remediation": 0.6}])
def test_invalid_weights(weights):
    with pytest.raises(ValueError):
        score_log({}, None, CONFIG | {"evaluation.log_weights": weights})


def test_half_even_without_intermediate_rounding():
    # 1/32 of 100 is 3.125; the only other available component scores 0.
    truth = dict(suspicious_sources=[], expected_remediation=[dict(action_code="A")] * 16)
    items = dict(suspicious_sources=[], timeline=[], remediation=[dict(action_code="A", target="")])
    weights = {"suspicious_source": 0.4, "timeline": 0.2, "remediation": 0.4}
    assert score_log(truth, items, CONFIG | {"evaluation.log_weights": weights}).practical_score == 3.12
