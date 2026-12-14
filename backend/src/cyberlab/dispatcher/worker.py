"""Log evaluation and evidence report queue consumer. Each transition owns a short transaction."""
import asyncio
import logging
from contextlib import asynccontextmanager
from datetime import timedelta

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.tasks import WORKER_KEY, Claim, ReportClaim, next_log_task, running_log_task
from cyberlab.db.models.events import Event
from cyberlab.dispatcher.handlers.log_evaluation import complete_log_task
from cyberlab.dispatcher.handlers.log_report import complete_log_report
from cyberlab.events import bus
from cyberlab.events.store import append_event


async def _event(db, task, name, **fields):
    return await append_event(db, Event(
        event_id=ClassesRepository.new_id("evt_"), session_id=task.session_id,
        aggregate_type="task", aggregate_id=task.task_id, event_type=name,
        payload_json=dict(task_id=task.task_id, agent_kind=task.agent_kind, **fields),
    ))


async def _notify(seq):
    try:
        await bus.notify_committed(seq)
    except Exception:
        logging.getLogger(__name__).warning("Committed task notification missed")


async def claim_one(factory):
    async with _guard(factory, False):
        return await _claim_one(factory)


async def _claim_one(factory):
    async with factory.begin() as db:
        task = await next_log_task(db)
        if task is None:
            return None
        task.status = "running"
        task.attempts += 1
        task.started_at = await db.scalar(select(func.clock_timestamp()))
        task.finished_at = task.error_code = None
        if (task.agent_kind, task.task_kind) == ("reporter", "report_draft"):
            claim = ReportClaim(task.task_id, task.attempts, task.started_at)
        elif (task.agent_kind, task.task_kind) == ("evaluator", "agent_run"):
            claim = Claim(task.task_id, task.attempts, task.started_at)
        else:
            raise ValueError("Invalid log task kind")
        timeout = task.timeout_seconds
        seq = await _event(db, task, "task.running", started_at=task.started_at.isoformat())
    await _notify(seq)
    return claim, timeout


async def _fail(factory, *, claim=None, restart=False, timeout=False):
    async with factory.begin() as db:
        task = await running_log_task(db, restart=restart, claim=claim)
        if task is None:
            return False
        now = await db.scalar(select(func.clock_timestamp()))
        expired = task.started_at is None or now >= task.started_at + timedelta(seconds=task.timeout_seconds)
        task.error_code = "AGENT_TIMEOUT" if timeout or (expired and not restart) else "INTERNAL_ERROR"
        if task.error_code == "AGENT_TIMEOUT" or task.attempts > min(task.max_attempts, 2):
            task.status, task.finished_at = "failed", now
            seq = await _event(db, task, "task.failed", error_code=task.error_code, attempts=task.attempts)
        else:
            task.status, task.started_at = "queued", None
            task.finished_at = None if restart else now
            seq = await _event(db, task, "task.queued", task_kind=task.task_kind, priority=task.priority)
    await _notify(seq)
    return True


@asynccontextmanager
async def _guard(factory, exclusive):
    # Session locks must never return to a pool or keep a transaction open.
    engine = create_async_engine(factory.kw["bind"].url, poolclass=NullPool)
    async with engine.connect() as guard:
        if await guard.scalar(select(func.current_user())) != "cyberlab_worker":
            raise PermissionError("Log worker requires cyberlab_worker")
        if exclusive:
            if not await guard.scalar(text(f"SELECT pg_try_advisory_lock({WORKER_KEY})")):
                raise RuntimeError("Log worker active")
            await guard.commit()
            # Recovery writes use the connection owning the exclusive lock.
            recovery = async_sessionmaker(guard)
            while await _fail(recovery, restart=True):
                pass
        if not await guard.scalar(text(f"SELECT pg_try_advisory_lock_shared({WORKER_KEY})")):
            raise RuntimeError("Log worker recovery active")
        if exclusive:
            await guard.scalar(text(f"SELECT pg_advisory_unlock({WORKER_KEY})"))
        await guard.commit()
        yield guard


async def recover_on_restart(factory):
    async with _guard(factory, True):
        pass


async def run_once(factory) -> bool:
    async with _guard(factory, False):
        return await _run_once(factory)


async def _run_once(factory) -> bool:
    if await _fail(factory):  # watchdog: only abandoned, expired tasks
        return True
    selected = await _claim_one(factory)
    if not selected:
        return False
    claim, timeout = selected
    try:
        async with asyncio.timeout(timeout), factory() as db:
            handler = complete_log_report if isinstance(claim, ReportClaim) else complete_log_task
            await handler(db, *claim)
    except Exception as error:
        # A concurrent cancellation, replacement claim or already committed
        # success (including a notification failure) fails the ownership guard.
        await _fail(factory, claim=claim, timeout=isinstance(error, TimeoutError))
    return True


async def run_worker(factory, stop: asyncio.Event, *, exclusive_restart=False):
    async with _guard(factory, exclusive_restart) as guard:
        while not stop.is_set():
            await guard.scalar(select(1))  # Stop if the lock connection was lost.
            await guard.commit()
            try:
                if await _run_once(factory):
                    continue
            except Exception:
                logging.getLogger(__name__).error("Task transaction failed; pending recovery")
            try:
                await asyncio.wait_for(stop.wait(), timeout=1)
            except TimeoutError:
                pass
