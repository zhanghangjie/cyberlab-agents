"""Log evaluation and atomic completion of an already claimed worker task."""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.agents.evaluator import PracticalBreakdown, score_log
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.evaluation import (
    assessment_parameters, execution_time, lock_assessment, read_log_evidence,
)
from cyberlab.common.db.repositories.tasks import worker_access
from cyberlab.db.models.evaluations import Evaluation
from cyberlab.db.models.events import Event
from cyberlab.events import bus
from cyberlab.events.store import append_event


async def assess_log_session(db: AsyncSession, session_id: str) -> PracticalBreakdown:
    return score_log(*await read_log_evidence(db, session_id))


async def complete_log_task(db: AsyncSession, task_id: str, attempts: int, started_at: datetime) -> bool:
    """Own the transaction. A stale claim has no effect; on error the caller handles retries."""
    pending = []
    async with db.begin():
        await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        if not await worker_access(db):
            return False
        claim = await lock_assessment(db, task_id, attempts, started_at)
        if claim is None:
            return False
        task, session = claim
        sid = session.session_id
        await execution_time(db, task)
        result = await assess_log_session(db, sid)
        weight, penalty = await assessment_parameters(db, session)
        missing = result.practical_score is None
        status = "missing_evidence" if missing else "auto_draft"
        eid = "evl_" + task_id[4:]
        refs = result.model_dump()
        refs.update(event_ids=[], sim_step_ids=[], artifact_ids=[], message_ids=[], degraded=True)
        db.add(Evaluation(
            evaluation_id=eid, session_id=sid, student_id=session.student_id,
            status=status, practical_score=result.practical_score, process_penalty=penalty,
            weight_config_id=weight.weight_config_id, weights_snapshot=weight.config_json,
            comment_text="证据不足，请教师复核。" if missing else "已按日志练习评分规则生成实战分，待教师复核。",
            evidence_refs=refs,
        ))
        finished = await execution_time(db, task)
        session.status, session.ended_at = "completed", finished
        task.status, task.finished_at = "succeeded", finished
        task.output_json = {"evaluation_id": eid}
        await db.flush()

        async def emit(name, aggregate, key, **payload):
            pending.append(await append_event(db, Event(
                event_id=ClassesRepository.new_id("evt_"), event_type=name,
                aggregate_type=aggregate, aggregate_id=key, session_id=sid,
                payload_json=payload,
            )))

        if missing:
            await emit("evaluation.missing_evidence", "evaluation", eid, evaluation_id=eid,
                       session_id=sid, missing_items=result.missing_items)
        else:
            await emit("evaluation.auto_draft", "evaluation", eid, evaluation_id=eid,
                       practical_score=result.practical_score, status=status)
        await emit("session.completed", "session", sid, session_id=sid, end_reason=session.end_reason,
                   evaluation_id=eid)
        await emit("task.succeeded", "task", task_id, task_id=task_id, agent_kind="evaluator",
                   duration_ms=int((finished - started_at).total_seconds() * 1000))
        await execution_time(db, task)
    for seq in pending:
        await bus.notify_committed(seq)
    return True
