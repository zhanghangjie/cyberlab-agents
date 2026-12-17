"""Worker-side read of one historical log evaluation snapshot (R-053)."""
import json
import re
from datetime import timedelta
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.config.validation import validate_value
from cyberlab.common.db.repositories.tasks import lock_task_output
from cyberlab.common.db.repositories.weight_configs import WeightConfigsRepository
from cyberlab.common.instants import stored_instant
from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.sessions import Session
from cyberlab.db.models.sim_runs import SimRun


def _check(ok):
    if not ok:
        raise ValueError


def _truth_timestamp(raw):
    _check(re.fullmatch(r"\d{4}-?\d\d-?\d\d[Tt ]\d\d:?\d\d(?::?\d\d)?(?:[.,]\d+)?(?:Z|[+-](?:[01]\d|2[0-3])(?::?[0-5]\d)?)", raw))
    stored_instant(raw)


def _rows(rows, required, optional="", limit=None, *, timestamp=stored_instant):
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
                    timestamp(value)
                if limit and key in ("reason", "description"):
                    _check(1 <= len(value) <= 500)


def _items(state, status):
    sub = state["submission"]
    if sub is None:
        _check(status == "running" and state["submitted_at"] is None)
        return None
    _check(status == "submitted" and set(sub) == {"version", "submission_id", "client_seq", "items"})
    stored_instant(state["submitted_at"])
    _check(re.fullmatch(r"sub_[0-7][0-9A-HJKMNP-TV-Z]{25}", sub["submission_id"]))
    _check(all(type(sub[k]) is int and sub[k] > 0 for k in ("version", "client_seq")))
    _check(sub["version"] <= sub["client_seq"])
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
        _rows(hidden.get("timeline_truth", []), "event_id occurred_at source_ip event_type", "description",
              timestamp=_truth_timestamp)
        _rows(hidden.get("expected_remediation", []), "action_code", "target description")
        keys = ("suspicious_sources", "timeline_truth", "expected_remediation")
        return {key: hidden[key] for key in keys if key in hidden}, _items(state, status), json.loads(config, parse_float=Decimal)
    except (KeyError, ValueError, TypeError, OverflowError):
        pass
    raise ValueError("Invalid log evidence")


async def lock_assessment(db, task_id, attempts, started_at):
    row = await lock_task_output(db, task_id)
    if row is None:
        return None
    task, output_is_null = row
    if not task or (task.status, task.attempts, task.started_at) != ("running", attempts, started_at):
        return None
    sid = task.session_id
    _check((task.priority, task.max_attempts, task.timeout_seconds) == (5, 2, 30))
    _check(output_is_null and task.finished_at is None and task.error_code is None)
    _check(sid and started_at and 1 <= attempts <= 3 and re.fullmatch(r"tsk_[0-7][0-9A-HJKMNP-TV-Z]{25}", task_id))
    _check(task.agent_kind == "evaluator" and task.task_kind == "agent_run"
           and task.idempotency_key == f"log-evaluation:{sid}" and task.input_json == {"session_id": sid})
    session = await db.get(Session, sid, with_for_update=True, populate_existing=True)
    _check(session and session.student_id == task.requester_id and session.status == "completing"
           and session.end_reason in ("student_end", "give_up"))
    assignment = await db.get(Assignment, session.assignment_id, populate_existing=True)
    _check(assignment and assignment.class_id == session.class_id and assignment.scenario_id == session.scenario_id)
    _check(await db.scalar(select(SimRun.ended_at).where(SimRun.session_id == sid)))
    return task, session


async def execution_time(db, task):
    now = await db.scalar(select(func.clock_timestamp()))
    if now >= task.started_at + timedelta(seconds=task.timeout_seconds):
        raise TimeoutError
    return now


async def assessment_parameters(db, session):
    weight = await WeightConfigsRepository(db).current(session.class_id)
    _check(weight and isinstance(weight.config_json, dict))
    values = weight.config_json
    _check(set(values) == {"practical", "innovation", "teamwork", "literacy"})
    _check(all(type(v) in (int, float) and 0 <= v <= 1 for v in values.values()))
    decimal = [Decimal(str(v)) for v in values.values()]
    _check(sum(decimal) == 1 and all(v == v.quantize(Decimal("0.0001")) for v in decimal))
    config, blocks, masks = (await db.execute(text("""
        SELECT (SELECT config_json FROM system_config WHERE config_key='evaluation.process_penalty'),
               count(*) FILTER (WHERE decision='block'), count(*) FILTER (WHERE decision='mask')
        FROM policy_events WHERE session_id=:sid
    """), {"sid": session.session_id})).one()
    validate_value("evaluation.process_penalty", config)
    penalty = min(config["cap"], blocks * config["block_weight"] + masks * config["mask_weight"])
    _check(penalty <= 20)
    return weight, penalty
