import unittest
from types import SimpleNamespace

from cyberlab.common.db.repositories.reports import report_evidence


class ReportBatchTests(unittest.IsolatedAsyncioTestCase):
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
