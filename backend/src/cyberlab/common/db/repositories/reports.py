"""Report claim, execution-time authorization and evidence integrity (R-057)."""
import json
import re
from decimal import Decimal

from sqlalchemy import select, text

from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.evaluation_read import read_evaluation
from cyberlab.common.db.repositories.tasks import lock_task_output
from cyberlab.common.report_template import log_draft
from cyberlab.db.models.agent_tasks import AgentTask
from cyberlab.db.models.reports import Report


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
    score = row.practical_score
    if missing:
        _require(score is None)
    else:
        _require(score is not None and type(score) is not bool and 0 <= score <= 100)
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
    locked = await lock_task_output(db, task_id)
    if locked is None:
        return None
    task, output_is_null = locked
    if not task or (task.status, task.attempts, task.started_at) != ("running", attempts, started_at):
        return None
    _require(started_at and 1 <= attempts <= 3 and output_is_null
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


class ReportDenied(Exception):
    """Expected rejection carrying only a contract error code."""


_WRITE_SCOPE = """
    SELECT s.student_id, s.class_id, s.assignment_id, s.scenario_id, s.status AS session_status,
           s.ended_at, c.status AS class_status, e.evaluation_id, e.status, e.version,
           e.comment_text, e.practical_score, e.innovation_score, e.teamwork_score, e.literacy_score,
           e.process_penalty, e.weighted_total, e.evaluator_teacher_id, e.confirmed_at,
           CAST(e.weights_snapshot AS text) AS weights, e.evidence_refs
    FROM sessions s JOIN classes c ON c.class_id=s.class_id
    JOIN users student ON student.user_id=s.student_id AND student.role='student' AND student.status='active'
    JOIN class_members m ON m.class_id=s.class_id AND m.student_id=s.student_id AND m.status='active'
    JOIN assignments a ON a.assignment_id=s.assignment_id AND a.class_id=s.class_id AND a.scenario_id=s.scenario_id
    JOIN scenarios sc ON sc.scenario_id=s.scenario_id AND sc.version=s.scenario_version AND sc.kind='log_analysis'
    LEFT JOIN evaluations e ON e.session_id=s.session_id
    WHERE s.session_id=:sid AND (e.evaluation_id IS NULL OR e.student_id=s.student_id)
      AND ((:role='student' AND s.student_id=:actor) OR (:role='teacher' AND c.teacher_id=:actor))
"""


async def lock_report_scope(db, sid, user, reauthenticate, *, report_id=None, review_id=None):
    if user.role not in ("student", "teacher") or "\0" in sid:
        raise ReportDenied("FORBIDDEN")
    params = dict(sid=sid, actor=user.user_id, role=user.role)
    target = (await db.execute(text(_WRITE_SCOPE + " FOR UPDATE OF s"), params)).one_or_none()
    if target is None:
        raise ReportDenied("FORBIDDEN")
    params.update(student=target.student_id, cid=target.class_id, aid=target.assignment_id, sc=target.scenario_id)
    for query in (
        "SELECT class_id FROM classes WHERE class_id=:cid",
        "SELECT user_id FROM users WHERE user_id IN (:student,:actor) ORDER BY user_id",
        "SELECT student_id FROM class_members WHERE class_id=:cid AND student_id=:student",
        "SELECT assignment_id FROM assignments WHERE assignment_id=:aid",
        "SELECT scenario_id FROM scenarios WHERE scenario_id=:sc",
    ):
        await db.execute(text(query + " FOR SHARE"), params)
    if review_id is not None:
        locked = await db.scalar(text("""
            SELECT evaluation_id FROM evaluations
            WHERE session_id=:sid AND evaluation_id=:eid FOR UPDATE
        """), dict(sid=sid, eid=review_id))
        if locked is None:
            raise ReportDenied("FORBIDDEN")
        await db.execute(text("SELECT report_id FROM reports WHERE session_id=:sid FOR SHARE"), params)
    else:
        await db.execute(text("SELECT evaluation_id FROM evaluations WHERE session_id=:sid FOR SHARE"), params)
    if report_id is not None:
        locked = await db.scalar(select(Report.report_id).where(
            Report.report_id == report_id, Report.session_id == sid).with_for_update())
        if locked is None:
            raise ReportDenied("FORBIDDEN")
    db.expire_all()
    current = await reauthenticate()
    if (current.user_id, current.role) != (user.user_id, user.role):
        raise ReportDenied("FORBIDDEN")
    row = (await db.execute(text(_WRITE_SCOPE), params)).one_or_none()
    if row is None:
        raise ReportDenied("FORBIDDEN")
    if report_id is None and review_id is None and row.class_status != "active":
        raise ReportDenied("CONFLICT")
    return row


async def request_report(db, sid, actor, row):
    if row.session_status != "completed":
        raise ReportDenied("CONFLICT")
    if row.evaluation_id is None:
        raise ReportDenied("NOT_FOUND")
    if row.status not in ("auto_draft", "missing_evidence"):
        raise ReportDenied("REPORT_LOCKED")
    _require(row.ended_at is not None)
    report_evidence(row)
    key = "log-report:" + sid
    # Do not invert the worker's task -> session lock order. The session lock
    # serializes creation, and the worker cannot commit a draft until it holds it.
    candidates = (await db.scalars(select(AgentTask).where(
        (AgentTask.idempotency_key == key) |
        ((AgentTask.session_id == sid) &
         ((AgentTask.agent_kind == "reporter") | (AgentTask.task_kind == "report_draft")))
    ).limit(2))).all()
    if len(candidates) > 1:
        raise ReportDenied("IDEMPOTENCY_CONFLICT")
    task = candidates[0] if candidates else None
    if task:
        try:
            _require(task.session_id == sid)
            rid = report_input(task, row.evaluation_id)
        except ValueError:
            raise ReportDenied("IDEMPOTENCY_CONFLICT") from None
    reports = (await db.execute(text("""
        SELECT report_id, version, status, student_id, evaluation_id FROM reports WHERE session_id=:sid LIMIT 2
    """), {"sid": sid})).all()
    if any(r.status != "draft" for r in reports):
        raise ReportDenied("REPORT_LOCKED")
    if task and task.status == "succeeded":
        _require(task.output_json == {"report_id": rid}
                 and reports == [(rid, 1, "draft", row.student_id, row.evaluation_id)])
    elif reports:
        raise ReportDenied("REPORT_LOCKED")
    if task:
        return task, rid, False
    tid = ClassesRepository.new_id("tsk_")
    rid = "rpt_" + tid[4:]
    task = AgentTask(task_id=tid, session_id=sid, requester_id=actor, agent_kind="reporter",
                     task_kind="report_draft", status="queued", priority=5, attempts=0,
                     max_attempts=2, timeout_seconds=30, idempotency_key=key,
                     input_json=dict(session_id=sid, evaluation_id=row.evaluation_id,
                                     report_id=rid, report_version=1))
    db.add(task)
    await db.flush()
    return task, rid, True


async def report_for_user(db, user, *, sid=None, rid=None, reauthenticate=None):
    if rid is not None:
        if user.role != "student" or "\0" in rid:
            raise ReportDenied("FORBIDDEN")
        sid = await db.scalar(select(Report.session_id).where(Report.report_id == rid))
        if sid is None:
            raise ReportDenied("FORBIDDEN")
        row = await lock_report_scope(db, sid, user, reauthenticate, report_id=rid)
    else:
        try:
            row = await read_evaluation(db, user, sid, by_session=True, for_report=True)
        except PermissionError:
            raise ReportDenied("FORBIDDEN") from None
        except LookupError:
            raise ReportDenied("NOT_FOUND") from None
    return row, await linked_report(db, user, sid, row, rid)


async def linked_report(db, user, sid, row, rid=None):
    records = (await db.scalars(select(Report).where(Report.session_id == sid).limit(2))).all()
    return check_report_links(user, row, records, rid)


def check_report_links(user, row, records, rid=None):
    if not records:
        _require(row.version != 2)
        raise ReportDenied("NOT_FOUND" if rid is None else "FORBIDDEN")
    if any(r.student_id != row.student_id or r.evaluation_id != row.evaluation_id for r in records):
        if user.role == "admin":
            raise ValueError
        raise ReportDenied("FORBIDDEN")
    if rid is not None and row.class_status != "active":
        raise ReportDenied("CONFLICT")
    _require(len(records) == 1 and (rid is None or records[0].report_id == rid))
    return records[0]


async def verify_report(db, row, report):
    task_id = report_task_id(row, report)
    task = await db.get(AgentTask, task_id)
    check_report_content(row, report, task)


def report_task_id(row, report):
    _require(report.version == 1 and report.status in ("draft", "student_confirmed"))
    _require(row.session_status == "completed" and row.ended_at is not None)
    _require(report.student_notes is report.teacher_comment is report.archived_at is None)
    return "tsk_" + report.report_id[4:]


def check_report_content(row, report, task):
    rid = report.report_id
    _require(task is not None and task.status == "succeeded" and task.session_id == report.session_id
             and report_input(task, report.evaluation_id) == rid and task.output_json == {"report_id": rid})
    markdown, sections = log_draft(row.ended_at, row.practical_score, report_evidence(row))
    _require(report.markdown_text == markdown and report.sections_json == sections
             and report.sections_json["degraded"] is True)
