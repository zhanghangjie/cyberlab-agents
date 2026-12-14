"""R-059 scoring is exact, based on immutable evidence and historical weights."""
from copy import deepcopy
from decimal import Decimal as D

import pytest

from cyberlab.common.review_scores import score_review

MANUAL = dict(innovation=80, teamwork=80, literacy=80)
WEIGHTS = dict.fromkeys((*MANUAL, "practical"), D("0.25"))
AUTO = dict(version=1, status="auto_draft", scores=dict(practical=0), process_penalty=20, weights_snapshot=WEIGHTS)
MISSING = dict(AUTO, status="missing_evidence", scores=dict(practical=None),
               weights_snapshot=dict(practical=0, teamwork=1, innovation=0, literacy=0))
GOOD, SUPPLEMENT = "已核实，表现良好。", "证据不足，已人工补评。"


@pytest.mark.parametrize("practical,total", [("80.02", "80.00"), ("80.06", "80.02"), ("0", "60"), ("100", "85")])
def test_half_even_and_original_score(practical, total):
    original = dict(AUTO, scores=dict(practical=D(practical)))
    before = deepcopy(original)
    result = score_review(original, MANUAL, None, "已核实，建议加强练习。")
    assert original == before and result["weights_snapshot"] == WEIGHTS
    assert result["scores"] == dict(MANUAL, practical=D(practical))
    assert result["weighted_total"] == D(total) and result["process_penalty"] == 20


def test_supplement_even_at_zero_weight():
    result = score_review(MISSING, MANUAL, 0, SUPPLEMENT)
    assert result["scores"]["practical"] == 0 and result["weighted_total"] == 80
    assert result["scores"]["teamwork"] == 80 and MISSING["scores"]["practical"] is None
    for record, score, comment in [(MISSING, None, SUPPLEMENT), (MISSING, 0, GOOD), (AUTO, 0, GOOD),
                                   (AUTO, 1, GOOD), (AUTO, None, SUPPLEMENT), (AUTO, None, GOOD + " ")]:
        with pytest.raises(ValueError):
            score_review(record, MANUAL, score, comment)


@pytest.mark.parametrize("invalid", [True, "80", D("NaN"), D("Infinity"), D("-0.01"), D("100.01"),
                                     D("80.00000000000000000000000000000001"), 80.0])
def test_no_lossy_conversion(invalid):
    with pytest.raises(ValueError):
        score_review(AUTO, dict(MANUAL, teamwork=invalid), None, GOOD)
    with pytest.raises(ValueError):
        score_review(MISSING, MANUAL, invalid, SUPPLEMENT)


@pytest.mark.parametrize("override", [dict(practical=0), dict(teamwork=True), dict(extra=0),
                                       dict(innovation=D("0.25001"), literacy=D("0.24999"))])
def test_invalid_snapshot(override):
    with pytest.raises(ValueError):
        score_review(dict(AUTO, weights_snapshot=WEIGHTS | override), MANUAL, None, GOOD)
