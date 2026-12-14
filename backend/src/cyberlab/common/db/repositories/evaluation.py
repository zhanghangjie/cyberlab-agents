"""Worker-side read of one historical log evaluation snapshot (R-053)."""
import json
import re
from datetime import datetime
from decimal import Decimal

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


def _check(ok):
    if not ok:
        raise ValueError


def _timestamp(raw):
    _check(re.fullmatch(r"\d{4}-?\d\d-?\d\d[Tt ]\d\d:?\d\d(?::?\d\d)?(?:[.,]\d+)?(?:Z|[+-](?:[01]\d|2[0-3])(?::?[0-5]\d)?)", raw))
    _check(datetime.fromisoformat(raw).tzinfo is not None)


def _rows(rows, required, optional="", limit=None):
    _check(isinstance(rows, list) and (limit is None or len(rows) <= limit))
    required, optional = set(required.split()), set(optional.split())
    for row in rows:
        _check(isinstance(row, dict) and required <= row.keys() <= required | optional)
        for key, value in row.items():
            if key == "weight":
                _check(type(value) in (int, float))
            else:
                _check(isinstance(value, str))
                if key == "occurred_at":
                    _timestamp(value)
                if limit and key in ("reason", "description"):
                    _check(1 <= len(value) <= 500)


def _items(state, status):
    sub = state["submission"]
    if sub is None:
        _check(status == "running" and state["submitted_at"] is None)
        return None
    _check(status == "submitted" and set(sub) == {"version", "submission_id", "client_seq", "items"})
    _timestamp(state["submitted_at"])
    _check(re.fullmatch(r"sub_[0-7][0-9A-HJKMNP-TV-Z]{25}", sub["submission_id"]))
    _check(all(type(sub[k]) is int and sub[k] > 0 for k in ("version", "client_seq")))
    items = sub["items"]
    _check(set(items) == {"suspicious_sources", "timeline", "remediation", "notes"})
    _check(items["notes"] is None or isinstance(items["notes"], str) and len(items["notes"]) <= 5000)
    _rows(items["suspicious_sources"], "source_ip reason", limit=100)
    _rows(items["timeline"], "occurred_at source_ip event_type description", limit=200)
    _rows(items["remediation"], "action_code target description", limit=100)
    return items


async def read_log_evidence(db: AsyncSession, session_id: str):
    rows = (await db.execute(text("""
        SELECT sc.spec_json->'hidden', sc.spec_json#>'{public,dataset,dataset_id}',
               s.scenario_id, r.scenario_id, r.state_json, r.seed, r.status,
               (SELECT CAST(jsonb_object_agg(config_key, config_json) AS text) FROM system_config
                WHERE config_key IN ('evaluation.log_weights', 'evaluation.log_match',
                                     'evaluation.min_available_components'))
        FROM sessions s JOIN scenarios sc ON sc.scenario_id=s.scenario_id AND sc.version=s.scenario_version
        JOIN sim_runs r ON r.session_id=s.session_id
        WHERE s.session_id=:sid AND sc.kind='log_analysis' LIMIT 2
    """), {"sid": session_id})).all()
    try:
        [(hidden, dataset, scenario, replica, state, seed, status, config)] = rows
        _check(isinstance(hidden, dict) and scenario == replica)
        _check(set(state) == {"dataset_id", "randomization_seed", "submission", "submitted_at"})
        _check(isinstance(dataset, str) and dataset and state["dataset_id"] == dataset)
        _check(seed and state["randomization_seed"] == seed)
        _rows(hidden.get("suspicious_sources", []), "source_ip", "reason weight")
        _rows(hidden.get("timeline_truth", []), "event_id occurred_at source_ip event_type", "description")
        _rows(hidden.get("expected_remediation", []), "action_code", "target description")
        keys = ("suspicious_sources", "timeline_truth", "expected_remediation")
        return {key: hidden[key] for key in keys if key in hidden}, _items(state, status), json.loads(config, parse_float=Decimal)
    except (KeyError, ValueError, TypeError, OverflowError):
        pass
    raise ValueError("Invalid log evidence")
