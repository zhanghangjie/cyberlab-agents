"""R-059: exercise the real review preconditions up to the first write, recording SQL."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from cyberlab.common.db.repositories.teacher_review import ReportDenied, initial_review
from cyberlab.common.review_scores import COMMENTS
from test_evaluation_page_consistency import NOW, USER, sample


class ReviewGuardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = sample("1")
        self.data.row.__dict__.update(class_id="c", assignment_id="a", scenario_id="logs", class_status="active")
        self.existing = True
        self.guard = None

    def expire_all(self):
        pass

    async def get(self, model, key):
        return self.data.task

    async def scalars(self, statement):
        return SimpleNamespace(all=lambda: [self.data.report])

    async def scalar(self, statement, params):
        sql = " ".join(str(statement).split())
        if "evaluation_revisions" in sql:
            self.guard = sql, params
            return self.existing and "FROM events" in sql
        return self.data.row.session_id if "SELECT session_id" in sql else self.data.row.evaluation_id

    async def execute(self, statement, params):
        sql = str(statement).strip()
        if sql.startswith("UPDATE evaluations"):
            raise AssertionError("reached UPDATE")
        self.assertTrue(sql.startswith("SELECT"))
        return SimpleNamespace(one_or_none=lambda: self.data.row, one=lambda: (NOW, None, None, None),
                               all=lambda: [self.data.event])

    async def apply(self, version=1):
        await initial_review(self, USER, self.data.row.evaluation_id, AsyncMock(return_value=USER), [], version,
                             dict(innovation=80, teamwork=80, literacy=80), None, COMMENTS[0])

    async def test_prior_review_event_blocks_write(self):
        with self.assertRaises(ValueError):
            await self.apply()
        sql, params = self.guard
        self.assertEqual(params, {"eid": self.data.row.evaluation_id})
        self.assertIn("evaluation.teacher_reviewed", sql)
        self.assertIn("evaluation.confirmed", sql)
        self.assertIn("(aggregate_id=:eid OR payload_json->>'evaluation_id'=:eid)", sql)

    async def test_clean_history_reaches_update(self):
        self.existing = False
        with self.assertRaisesRegex(AssertionError, "reached UPDATE"):
            await self.apply()

    async def test_stale_version_precedes_history_check(self):
        with self.assertRaisesRegex(ReportDenied, "EVALUATION_VERSION_CONFLICT"):
            await self.apply(version=2)
        self.assertIsNone(self.guard)
