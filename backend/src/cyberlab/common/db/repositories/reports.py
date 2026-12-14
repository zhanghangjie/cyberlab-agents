"""Report claim, execution-time authorization and evidence integrity (R-057)."""
import json
import re
from decimal import Decimal

from sqlalchemy import text

from cyberlab.db.models.agent_tasks import AgentTask


def _require(valid):
    if not valid:
        raise ValueError("Invalid report source")


def report_evidence(row):
    """Validate the automatic projection before exporting any evidence."""
    missing = row.status == "missing_evidence"
    comment = "证据不足，请教师复核。" if missing else "已按日志练习评分规则生成实战分，待教师复核。"
    _require(row.version == 1 and row.status in ("auto_draft", "missing_evidence") and row.comment_text == comment)
    _require(0 <= row.process_penalty <= 20 and all(value is None for value in (
        row.innovation_score, row.literacy_score, row.teamwork_score, row.weighted_total,
        row.evaluator_teacher_id, row.confirmed_at)))
    _require(row.practical_score is None if missing else 0 <= row.practical_score <= 100)
    weights = json.loads(row.weights, parse_float=Decimal, parse_int=Decimal)
    _require(isinstance(weights, dict) and weights.keys() == {"practical", "innovation", "teamwork", "literacy"})
    _require(all(type(v) is Decimal and 0 <= v <= 1 and v == v.quantize(Decimal("0.0001"))
                 for v in weights.values()) and sum(weights.values()) == 1)
    refs = row.evidence_refs
    _require(isinstance(refs, dict) and refs.get("kind") == "log_analysis"
             and refs.get("formula_version") == "v1" and refs.get("degraded") is True)
    _require(all(refs.get(k) == [] for k in ("event_ids", "sim_step_ids", "artifact_ids", "message_ids")))
    items = refs.get("missing_items")
    _require(isinstance(items, list) and (items or not missing))
    _require((missing and items == ["submission"])
             or items == [k for k in ("suspicious_source", "timeline", "remediation") if k in items])
    return items


def report_input(task, evaluation_id):
    sid = task.session_id
    _require(sid and re.fullmatch(r"tsk_[0-7][0-9A-HJKMNP-TV-Z]{25}", task.task_id))
    _require((task.agent_kind, task.task_kind, task.priority, task.max_attempts, task.timeout_seconds)
             == ("reporter", "report_draft", 5, 2, 30))
    rid = "rpt_" + task.task_id[4:]
    _require(task.idempotency_key == "log-report:" + sid and task.input_json == {
        "session_id": sid, "evaluation_id": evaluation_id, "report_id": rid, "report_version": 1,
    } and type(task.input_json["report_version"]) is int)
    return rid


async def lock_report(db, task_id, attempts, started_at):
    task = await db.get(AgentTask, task_id, with_for_update=True, populate_existing=True)
    if not task or (task.status, task.attempts, task.started_at) != ("running", attempts, started_at):
        return None
    _require(started_at and 1 <= attempts <= 3 and task.output_json is None
             and task.finished_at is None and task.error_code is None)
    ended = await db.scalar(text("""
        SELECT ended_at FROM sessions WHERE session_id=:sid AND status='completed' FOR UPDATE
    """), {"sid": task.session_id})
    _require(ended is not None)
    # Only lock the evaluation. Membership, accounts and assignment are read-only for this role.
    row = (await db.execute(text("""
        SELECT e.evaluation_id, e.student_id, e.status, e.version, e.comment_text, e.practical_score,
               e.process_penalty, e.innovation_score, e.literacy_score, e.teamwork_score, e.weighted_total,
               e.evaluator_teacher_id, e.confirmed_at, CAST(e.weights_snapshot AS text) AS weights, e.evidence_refs
        FROM sessions s JOIN evaluations e ON e.session_id=s.session_id AND e.student_id=s.student_id
        JOIN assignments a ON a.assignment_id=s.assignment_id AND a.scenario_id=s.scenario_id AND a.class_id=s.class_id
        JOIN scenarios sc ON sc.scenario_id=s.scenario_id AND sc.version=s.scenario_version AND sc.kind='log_analysis'
        JOIN classes c ON c.class_id=s.class_id AND c.status='active'
        JOIN class_members m ON m.class_id=s.class_id AND m.student_id=s.student_id AND m.status='active'
        JOIN users u ON u.user_id=s.student_id AND u.role='student' AND u.status='active'
        JOIN users actor ON actor.user_id=:requester AND actor.status='active'
        WHERE s.session_id=:sid AND (actor.user_id=s.student_id OR
              (actor.role='teacher' AND actor.user_id=c.teacher_id))
          AND NOT EXISTS (SELECT 1 FROM reports r WHERE r.session_id=s.session_id)
        FOR UPDATE OF e
    """), {"sid": task.session_id, "requester": task.requester_id})).one_or_none()
    _require(row is not None)
    return task, row, report_input(task, row.evaluation_id), ended, report_evidence(row)
