"""Deterministic log practical assessment. No database, LLM or student text in results."""
from collections import Counter
from datetime import UTC, datetime, timedelta
from decimal import Context, Decimal, localcontext
from fractions import Fraction
from ipaddress import ip_address
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from cyberlab.common.config.validation import validate_value


class PracticalLogSuspiciousSourceComponent(BaseModel, extra="forbid"):
    name: Literal["suspicious_source"]
    score: float
    weight: float
    available: bool
    precision: float
    recall: float
    f1: float
    tp: int
    fp: int
    fn: int


class PracticalTimelineComponent(BaseModel, extra="forbid"):
    name: Literal["timeline"]
    score: float
    weight: float
    available: bool
    matched: int
    truth_total: int
    tolerance_seconds: int


class PracticalRemediationComponent(BaseModel, extra="forbid"):
    name: Literal["remediation"]
    score: float
    weight: float
    available: bool
    matched: int
    truth_total: int


PracticalComponent = Annotated[PracticalLogSuspiciousSourceComponent | PracticalTimelineComponent |
                               PracticalRemediationComponent, Field(discriminator="name")]


class PracticalBreakdown(BaseModel, extra="forbid"):
    formula_version: Literal["v1"]
    kind: Literal["log_analysis"]
    components: list[PracticalComponent]
    weights_used: dict[str, float]
    available_weight_sum: float
    practical_score: float | None
    missing_items: list[str]


def _ip(raw, truth):
    try:
        if "%" in raw:
            raise ValueError
        addr = ip_address(raw)
        return getattr(addr, "ipv4_mapped", None) or addr
    except ValueError:
        if truth:
            raise
        return raw  # distinct invalid strings count as false positives, never as IPs


def _timeline(entries, truth):
    for row in entries:
        at = datetime.fromisoformat(row["occurred_at"])
        if at.tzinfo is None:
            raise ValueError
        yield at.astimezone(UTC), _ip(row["source_ip"], truth), row["event_type"]


def _matches(expected, answers, tolerance):
    remaining = dict(enumerate(_timeline(answers, False)))
    for at, ip, kind in sorted(_timeline(expected, True), key=lambda item: item[0]):
        best = min(((abs(t - at), i) for i, (t, addr, event) in remaining.items()
                    if addr == ip and event == kind), default=None)
        if best and best[0] <= timedelta(seconds=tolerance):
            del remaining[best[1]]
    return len(answers) - len(remaining)


def _actions(expected, answers):
    counts = Counter((x["action_code"], x["target"]) for x in answers)
    exact = Counter((x["action_code"], x["target"]) for x in expected if x.get("target"))
    wild = Counter(x["action_code"] for x in expected if not x.get("target"))
    used = counts & exact
    rest = Counter(code for code, _ in (counts - used).elements())
    return used.total() + (rest & wild).total()


_NAMES = ("suspicious_source", "timeline", "remediation")


def _score(hidden, items, config):
    for name in ("evaluation.log_weights", "evaluation.log_match", "evaluation.min_available_components"):
        validate_value(name, config[name])
    weights = {k: Decimal(str(v)) for k, v in config["evaluation.log_weights"].items()}
    tolerance = config["evaluation.log_match"]["timeline_tolerance_seconds"]
    expected = hidden.get("suspicious_sources", [])
    timeline, actions = hidden.get("timeline_truth", []), hidden.get("expected_remediation", [])
    valid = ("suspicious_sources" in hidden, bool(timeline), bool(actions))
    truth = {_ip(x["source_ip"], True) for x in expected}
    if items is None:
        valid = (False,) * 3
        items = dict(suspicious_sources=[], timeline=[], remediation=[])
    given = {_ip(x["source_ip"], False) for x in items["suspicious_sources"]}
    tp = len(truth & given)
    f1 = Fraction(2 * tp, len(truth) + len(given) or 1)
    matched = _matches(timeline, items["timeline"], tolerance)
    resolved = _actions(actions, items["remediation"])
    ratios = (f1, Fraction(matched, len(timeline) or 1), Fraction(resolved, len(actions) or 1))
    stats = [dict(tp=tp, fp=len(given)-tp, fn=len(truth)-tp,
                  precision=tp/(len(given) or 1), recall=tp/(len(truth) or 1), f1=float(f1)),
             dict(matched=matched, truth_total=len(timeline)), dict(matched=resolved, truth_total=len(actions))]
    components, missing = [], []
    total, available = Fraction(), Decimal()
    for name, ok, ratio, fields in zip(_NAMES, valid, ratios, stats, strict=True):
        if ok:
            available += weights[name]
            total += Fraction(weights[name]) * ratio * 100
        else:
            fields = dict.fromkeys(fields, 0)
            missing.append(name)
        components.append(dict(name=name, available=ok, score=float(100 * ratio) if ok else 0,
                               weight=weights[name], **fields))
    components[1]["tolerance_seconds"] = tolerance
    # Exact rational arithmetic over decimal weights, ties to even only at the final cent.
    practical = None
    if available and sum(valid) >= config["evaluation.min_available_components"]:
        practical = float(round(total / Fraction(available), 2))
    return PracticalBreakdown(formula_version="v1", kind="log_analysis", components=components,
                              weights_used=weights, available_weight_sum=available,
                              practical_score=practical, missing_items=missing)


def score_log(hidden, items, config) -> PracticalBreakdown:
    """Score the trusted repository snapshot, excluding all raw evidence from diagnostics."""
    try:
        with localcontext(Context()):
            result = _score(hidden, items, config)
            if items is None:
                result.missing_items = ["submission"]
            return result
    except (ArithmeticError, ValueError, KeyError, TypeError, AttributeError):
        pass
    raise ValueError("Invalid assessment input")
