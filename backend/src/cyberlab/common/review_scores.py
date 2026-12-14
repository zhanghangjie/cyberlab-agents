"""Exact initial-review scoring and revision snapshots (R-059)."""
from decimal import Decimal, ROUND_HALF_EVEN

from cyberlab.common.config.codec import decode

MANUAL = ("innovation", "teamwork", "literacy")
DIMENSIONS = ("practical", *MANUAL)
COMMENTS = ("已核实，表现良好。", "已核实，建议加强练习。")
SUPPLEMENT = "证据不足，已人工补评。"


def number(value, maximum=100, unit=Decimal("0.01")):
    if type(value) not in (int, Decimal):
        raise ValueError
    exact = Decimal(value)
    if not exact.is_finite() or not 0 <= exact <= maximum or exact != exact.quantize(unit):
        raise ValueError
    return exact.quantize(unit)


def snapshot(row):
    return dict(version=row.version, status=row.status, comment_text=row.comment_text,
                scores={k: getattr(row, k + "_score") for k in DIMENSIONS},
                weighted_total=row.weighted_total, process_penalty=row.process_penalty,
                weights_snapshot=decode(row.weights))


def score_review(old, manual, practical, comment):
    """Input is a verified v1 snapshot plus raw, exact JSON numbers."""
    if not isinstance(manual, dict) or manual.keys() != set(MANUAL):
        raise ValueError
    if old["status"] == "auto_draft":
        if practical is not None or comment not in COMMENTS:
            raise ValueError
        practical = old["scores"]["practical"]
    elif old["status"] != "missing_evidence" or comment != SUPPLEMENT:
        raise ValueError
    scores = {k: number(v) for k, v in dict(manual, practical=practical).items()}
    weights = old["weights_snapshot"]
    if not isinstance(weights, dict) or weights.keys() != set(DIMENSIONS):
        raise ValueError
    factors = {k: number(v, 1, Decimal("0.0001")) for k, v in weights.items()}
    if sum(factors.values()) != 1:
        raise ValueError
    total = sum(scores[k] * factors[k] for k in DIMENSIONS)
    return dict(old, version=2, status="confirmed", comment_text=comment, scores=scores,
                weighted_total=total.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN))
