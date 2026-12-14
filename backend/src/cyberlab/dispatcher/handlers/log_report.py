"""Atomic completion of an already claimed evidence report (R-057)."""
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.agents.reporter import log_draft
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.evaluation import execution_time
from cyberlab.common.db.repositories.reports import lock_report
from cyberlab.common.db.repositories.tasks import worker_access
from cyberlab.db.models.events import Event
from cyberlab.db.models.reports import Report
from cyberlab.events import bus
from cyberlab.events.store import append_event


async def complete_log_report(db: AsyncSession, task_id: str, attempts: int, started_at: datetime) -> bool:
    pending = []
    async with db.begin():
        await db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        if not await worker_access(db):
            return False
        claim = await lock_report(db, task_id, attempts, started_at)
        if claim is None:
            return False
        task, row, rid, ended, missing = claim
        await execution_time(db, task)
        markdown, sections = log_draft(ended, row.practical_score, missing)
        db.add(Report(report_id=rid, session_id=task.session_id, evaluation_id=row.evaluation_id,
                      student_id=row.student_id, status="draft", version=1,
                      markdown_text=markdown, sections_json=sections))
        task.finished_at = await execution_time(db, task)
        task.status, task.output_json = "succeeded", {"report_id": rid}
        await db.flush()

        async def emit(name, aggregate, key, **payload):
            pending.append(await append_event(db, Event(
                event_id=ClassesRepository.new_id("evt_"), session_id=task.session_id,
                event_type=name, aggregate_type=aggregate, aggregate_id=key, payload_json=payload,
            )))

        await emit("report.draft", "report", rid, report_id=rid, version=1, degraded=True)
        await emit("task.succeeded", "task", task_id, task_id=task_id, agent_kind="reporter",
                   duration_ms=int((task.finished_at - started_at).total_seconds() * 1000))
        await execution_time(db, task)
    for seq in pending:
        await bus.notify_committed(seq)
    return True
