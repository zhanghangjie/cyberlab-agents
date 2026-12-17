"""Scoped PostgreSQL queue operations for the isolated log worker (R-054/R-057)."""
from datetime import datetime
from typing import NamedTuple

from sqlalchemy import select, text

from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.db.models.agent_tasks import AgentTask


WORKER_KEY = "hashtextextended('cyberlab.log_worker.restart', 0)"


async def worker_access(db, *, restart=False):
    lock = "pg_try_advisory_xact_lock" if restart else "pg_try_advisory_xact_lock_shared"
    role, granted = (await db.execute(text(f"SELECT current_user, {lock}({WORKER_KEY})"))).one()
    if role != "cyberlab_worker":
        raise PermissionError("Log worker requires cyberlab_worker")
    return granted


class Claim(NamedTuple):
    task_id: str
    attempts: int
    started_at: datetime


class ReportClaim(Claim):
    """Same ownership token, routed only from the validated report queue scope."""


def log_task(session_id: str, student_id: str) -> AgentTask:
    return AgentTask(
        task_id=ClassesRepository.new_id("tsk_"), session_id=session_id, requester_id=student_id,
        agent_kind="evaluator", task_kind="agent_run", status="queued", priority=5,
        attempts=0, max_attempts=2, timeout_seconds=30,
        idempotency_key="log-evaluation:" + session_id, input_json={"session_id": session_id},
    )


# Keep mutable requester permissions out of the queue predicate. The execution
# transaction must reject revoked access, including for an already running claim.
_SCOPE = """
    SELECT t.task_id FROM agent_tasks t
    JOIN sessions s ON s.session_id=t.session_id
    JOIN scenarios sc ON sc.scenario_id=s.scenario_id AND sc.kind='log_analysis'
    WHERE t.task_id ~ '^tsk_[0-7][0-9A-HJKMNP-TV-Z]{25}$'
      AND t.priority=5 AND t.max_attempts=2 AND t.timeout_seconds=30
      AND t.output_json IS NULL
      AND ((t.status='queued' AND t.started_at IS NULL AND t.attempts BETWEEN 0 AND 2
            AND (t.error_code IS NULL OR t.error_code='INTERNAL_ERROR'))
           OR (t.status='running' AND t.started_at IS NOT NULL AND t.attempts BETWEEN 1 AND 3
               AND t.finished_at IS NULL AND t.error_code IS NULL))
      AND (
        (t.agent_kind='evaluator' AND t.task_kind='agent_run' AND s.student_id=t.requester_id
         AND t.idempotency_key='log-evaluation:' || t.session_id
         AND t.input_json=jsonb_build_object('session_id', t.session_id)
         AND s.status='completing' AND s.end_reason IN ('student_end','give_up'))
        OR
        (t.agent_kind='reporter' AND t.task_kind='report_draft'
         AND s.status='completed' AND sc.version=s.scenario_version
         AND t.idempotency_key='log-report:' || t.session_id
         AND t.input_json->>'report_version'='1'
         AND EXISTS (SELECT 1 FROM assignments a WHERE a.assignment_id=s.assignment_id
                     AND a.class_id=s.class_id AND a.scenario_id=s.scenario_id)
         AND EXISTS (
             SELECT 1 FROM evaluations e
             WHERE e.session_id=s.session_id AND e.student_id=s.student_id
               AND t.input_json=jsonb_build_object(
                   'session_id', s.session_id, 'evaluation_id', e.evaluation_id,
                   'report_id', 'rpt_' || substr(t.task_id,5), 'report_version', 1)
         ))
      )
"""
_LOCK = " ORDER BY t.priority, t.created_at, t.task_id LIMIT 1 FOR UPDATE OF t SKIP LOCKED"
_BUSY = """
    SELECT 1 FROM agent_tasks busy WHERE busy.agent_kind=t.agent_kind
    AND busy.session_id=t.session_id AND busy.status='running'
"""
# While queued, finished_at records the last failed attempt, not task completion.
_NEXT = text(_SCOPE + """
    AND t.status='queued' AND t.attempts <= LEAST(t.max_attempts, 2)
    AND (t.finished_at IS NULL OR t.finished_at +
        CASE WHEN t.attempts=1 THEN interval '1 second' ELSE interval '3 seconds' END <= statement_timestamp())
    AND NOT EXISTS (""" + _BUSY + ")" + _LOCK)
_RECOVER = text(_SCOPE + """
    AND t.status='running' AND (:restart OR
        t.started_at + t.timeout_seconds * interval '1 second' <= statement_timestamp())
""" + _LOCK)


async def lock_task_output(db, task_id):
    """Distinguish SQL NULL from JSON null in the same read that locks the task."""
    query = (select(AgentTask, AgentTask.output_json.is_(None))
             .where(AgentTask.task_id == task_id).with_for_update().execution_options(populate_existing=True))
    return (await db.execute(query)).one_or_none()


async def next_log_task(db):
    if not await worker_access(db):
        return None
    task_id = await db.scalar(_NEXT)
    if task_id is None:
        return None
    task = await db.get(AgentTask, task_id)
    # The group namespace is independent of the student and event bigint locks.
    if not await db.scalar(text("SELECT pg_try_advisory_xact_lock(hashtext(:sid), hashtext(:agent))"),
                           {"sid": task.session_id, "agent": task.agent_kind}):
        return None
    # A concurrent claimant might have committed since the candidate query.
    busy = select(AgentTask.task_id).where(
        AgentTask.session_id == task.session_id, AgentTask.agent_kind == task.agent_kind,
        AgentTask.status == "running",
    )
    if await db.scalar(busy):
        return None
    return task


async def running_log_task(db, *, restart=False, claim=None):
    if not await worker_access(db, restart=restart):
        return None
    if claim is None:
        task_id = await db.scalar(_RECOVER, {"restart": restart})
    else:
        task_id = await db.scalar(text(_SCOPE + """
            AND t.task_id=:task_id AND t.status='running' AND t.attempts=:attempts
            AND t.started_at=:started_at AND t.agent_kind=:agent_kind FOR UPDATE OF t
        """), dict(claim._asdict(), agent_kind="reporter" if isinstance(claim, ReportClaim) else "evaluator"))
    return await db.get(AgentTask, task_id) if task_id else None
