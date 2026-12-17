"""§3.3.9: validate the locked evaluation task before scoring or completing a session."""
import unittest
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from cyberlab.common.db.repositories.evaluation import execution_time, lock_assessment
from cyberlab.common.db.repositories.reports import lock_report
from cyberlab.common.db.repositories.tasks import log_task
from cyberlab.db.models.agent_tasks import AgentTask
from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.sessions import Session

START = datetime(2026, 1, 1, tzinfo=UTC)


class RecordedReads:
    def __init__(self, **changes):
        self.task = log_task("s", "u")
        self.task.status, self.task.attempts, self.task.started_at = "running", 1, START
        for field, value in changes.items():
            setattr(self.task, field, value)
        self.session = SimpleNamespace(student_id="u", status="completing", end_reason="student_end",
                                       assignment_id="a", class_id="c", scenario_id="logs")
        self.now = START
        self.reads = []
        self.output_is_null = self.task.output_json is None

    async def execute(self, query):
        sql = str(query)
        assert "agent_tasks.output_json IS NULL" in sql and "WHERE agent_tasks.task_id =" in sql
        key, = query.compile().params.values()
        self.reads.append((AgentTask, key, query.get_execution_options()["populate_existing"], "FOR UPDATE" in sql))
        return SimpleNamespace(one_or_none=lambda: (self.task, self.output_is_null) if self.task else None)

    async def get(self, model, key, *, populate_existing, with_for_update=False):
        self.reads.append((model, key, populate_existing, with_for_update))
        return {AgentTask: self.task, Session: self.session,
                Assignment: SimpleNamespace(class_id="c", scenario_id="logs")}[model]

    async def scalar(self, query):
        return self.now if "clock_timestamp" in str(query) else START


class LogClaimIntegrityTests(unittest.IsolatedAsyncioTestCase):
    async def test_each_valid_attempt_and_exact_timeout(self):
        for attempt in (1, 2, 3):
            with self.subTest(attempt=attempt):
                db = RecordedReads(attempts=attempt)
                task, session = await lock_assessment(db, db.task.task_id, attempt, START)
                self.assertIs(task, db.task)
                self.assertIs(session, db.session)
                self.assertEqual(db.reads, [(AgentTask, task.task_id, True, True),
                                            (Session, "s", True, True), (Assignment, "a", True, False)])
                db.now = START + timedelta(seconds=30, microseconds=-1)
                self.assertEqual(await execution_time(db, task), db.now)
                db.now += timedelta(microseconds=1)
                with self.assertRaises(TimeoutError):
                    await execution_time(db, task)

    async def test_stale_or_terminal_claim_is_ignored(self):
        for change in (dict(attempts=2), dict(started_at=START + timedelta(microseconds=1)),
                       dict(status="queued"), dict(status="cancelled"), dict(status="failed"),
                       dict(status="succeeded")):
            with self.subTest(change=change):
                db = RecordedReads(**change)
                self.assertIsNone(await lock_assessment(db, db.task.task_id, 1, START))
                self.assertEqual(db.reads, [(AgentTask, db.task.task_id, True, True)])

    async def test_json_null_is_not_sql_null(self):
        db = RecordedReads()
        db.output_is_null = False
        key = db.task.task_id
        with self.assertRaises(ValueError):
            await lock_assessment(db, key, 1, START)
        self.assertEqual(db.reads, [(AgentTask, key, True, True)])
        self.assertIsNone(await lock_assessment(db, key, 2, START))
        db.task = None
        self.assertIsNone(await lock_assessment(db, key, 1, START))

    async def test_report_json_null_rejected_before_session_lock(self):
        db = RecordedReads(agent_kind="reporter", task_kind="report_draft", idempotency_key="log-report:s")
        key = db.task.task_id
        db.task.input_json = dict(session_id="s", evaluation_id="e", report_id="rpt_" + key[4:], report_version=1)
        db.output_is_null = False
        db.scalar = AsyncMock(side_effect=AssertionError("unexpected session lock"))
        with self.assertRaisesRegex(ValueError, "Invalid report source"):
            await lock_report(db, key, 1, START)
        self.assertEqual(db.reads, [(AgentTask, key, True, True)])
        self.assertIsNone(await lock_report(db, key, 2, START))
        db.task = None
        self.assertIsNone(await lock_report(db, key, 1, START))

    async def test_corrupt_running_task_never_reaches_session(self):
        for change in (dict(priority=4), dict(max_attempts=1), dict(max_attempts=3),
                       dict(timeout_seconds=31), dict(timeout_seconds=29), dict(attempts=0),
                       dict(attempts=4), dict(started_at=None), dict(output_json={}),
                       dict(error_code="INTERNAL_ERROR"), dict(finished_at=START)):
            with self.subTest(change=change):
                db = RecordedReads(**change)
                task = db.task
                with self.assertRaises(ValueError):
                    await lock_assessment(db, task.task_id, task.attempts, task.started_at)
                self.assertEqual(db.reads, [(AgentTask, task.task_id, True, True)])
                self.assertEqual({k: getattr(task, k) for k in change}, change)
