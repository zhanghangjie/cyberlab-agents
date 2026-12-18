"""§3.3.16: pre-query rejection, version boundaries and automatic evidence."""
import unittest
from datetime import UTC, datetime
from types import SimpleNamespace

from cyberlab.common.db.repositories.evaluation_batch import (
    _review_ids, verify_report_batch, verify_review_batch,
)
from cyberlab.common.db.repositories.evaluation_review import check_confirmation_status
from cyberlab.common.db.repositories.reports import report_evidence


class ReportBatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_empty_and_invalid_keys_without_a_database(self):
        self.assertEqual(await verify_report_batch(None, None, [], []), [])
        self.assertIsNone(await verify_review_batch(None, None, []))
        row = SimpleNamespace(version=1, evaluation_id="a")
        with self.assertRaises(ValueError):
            await verify_review_batch(None, None, [row])
        for rows, keys in (([], ["r"]), ([row], []), ([row, row], ["r", "s"]),
                           ([row, SimpleNamespace(version=1, evaluation_id="b")], ["r", "r"])):
            with self.assertRaises(ValueError):
                await verify_report_batch(None, None, rows, keys)

    def test_only_reviewed_rows_need_revisions(self):
        auto = SimpleNamespace(version=1, evaluation_id="a")
        final = dict(version=2, status="confirmed", evaluation_id="b",
                     confirmed_at=datetime(2026, 1, 1, tzinfo=UTC), evaluator_teacher_id="t")
        reviewed = SimpleNamespace(**final)
        self.assertEqual(_review_ids([reviewed, auto], review_only=False), ["b"])
        self.assertEqual(_review_ids([reviewed], review_only=True), ["b"])
        for change in ({"version": True}, {"version": 2.0}, {"version": 3},
                       {"status": "auto_draft"}, {"confirmed_at": None}, {"evaluator_teacher_id": None}):
            with self.assertRaises(ValueError):
                _review_ids([SimpleNamespace(**(final | change))], review_only=False)
        with self.assertRaises(ValueError):
            check_confirmation_status(SimpleNamespace(status="draft"))

    def test_automatic_evidence_requires_original_zero_and_template(self):
        row = SimpleNamespace(
            version=1, status="auto_draft", practical_score=0, process_penalty=0,
            innovation_score=None, literacy_score=None, teamwork_score=None, weighted_total=None,
            evaluator_teacher_id=None, confirmed_at=None,
            comment_text="已按日志练习评分规则生成实战分，待教师复核。",
            weights='{"practical":0.5,"innovation":0.2,"teamwork":0.1,"literacy":0.2}',
            evidence_refs=dict(kind="log_analysis", formula_version="v1", degraded=True, missing_items=[],
                               event_ids=[], sim_step_ids=[], artifact_ids=[], message_ids=[]),
        )
        self.assertEqual(report_evidence(row), [])
        for change in ({"practical_score": None}, {"practical_score": False},
                       {"comment_text": "changed"}, {"status": "confirmed"}):
            with self.assertRaises(ValueError):
                report_evidence(SimpleNamespace(**(vars(row) | change)))
