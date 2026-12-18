"""US-013/026: distinguish missing evidence and zero across both review versions."""
import unittest
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace

from cyberlab.agents.evaluator import score_log
from cyberlab.api.schemas.evaluations import TeacherReviewRequest
from cyberlab.api.v1.evaluations import _project, _view
from cyberlab.common.config.codec import encode
from cyberlab.common.db.repositories.evaluation_review import check_review_header, check_review_revisions
from cyberlab.common.db.repositories.reports import check_report_content, report_evidence
from cyberlab.common.report_template import log_draft
from cyberlab.common.review_scores import score_review, snapshot

NOW = datetime(2026, 1, 2, tzinfo=UTC)
ZERO = Decimal("0.00")
EMPTY = dict(suspicious_sources=[], timeline=[], remediation=[], notes=None)
TRUTH = dict(suspicious_sources=[], expected_remediation=[dict(action_code="A")])
FULL = dict(TRUTH, timeline_truth=[dict(event_id="e", occurred_at="2026-01-01T10:00:00Z",
                                       event_type="visit", source_ip="192.0.2.1")])
REVIEW = "已核实，表现良好。"
SUPPLEMENT = "证据不足，已人工补评。"


def draft(hidden, items, minimum):
    config = {
        "evaluation.log_weights": {"suspicious_source": 0.5, "timeline": 0.3, "remediation": 0.2},
        "evaluation.log_match": {"timeline_tolerance_seconds": 60},
        "evaluation.min_available_components": minimum,
    }
    score = score_log(hidden, items, config)
    refs = score.model_dump()
    refs.update(degraded=True, event_ids=[], sim_step_ids=[], artifact_ids=[], message_ids=[])
    missing = score.practical_score is None
    return SimpleNamespace(
        session_id="s", student_id="u", evaluation_id="e", version=1, created_at=NOW, ended_at=NOW,
        status="missing_evidence" if missing else "auto_draft", session_status="completed",
        comment_text="证据不足，请教师复核。" if missing else "已按日志练习评分规则生成实战分，待教师复核。",
        practical_score=None if missing else Decimal(str(score.practical_score)),
        innovation_score=None, teamwork_score=None, literacy_score=None, process_penalty=ZERO,
        weighted_total=None, evaluator_teacher_id=None, confirmed_at=None, evidence_refs=refs, refs=encode(refs),
        weights=encode(dict(practical=0, innovation=1, teamwork=0, literacy=0)),
    )


def request_scores(value, comment):
    body = encode(dict(manual_scores=dict(innovation=0, teamwork=0, literacy=0), expected_version=1,
                       practical_score=value, comment_text=comment)).encode()
    return TeacherReviewRequest.model_validate_json(body).exact_scores(body)


class EvaluationZeroTests(unittest.TestCase):
    def test_zero_and_missing_across_review_and_frozen_report(self):
        for truth, items, minimum, expected, absent in (
            (FULL, EMPTY, 3, ZERO, []),
            (TRUTH, EMPTY, 2, ZERO, ["timeline"]),
            (TRUTH, EMPTY, 3, None, ["timeline"]),
            (FULL, None, 2, None, ["submission"]),
        ):
            with self.subTest(minimum=minimum, expected=expected, absent=absent):
                row = draft(truth, items, minimum)
                view = _project(row)
                missing = expected is None
                self.assertEqual(view.status, "missing_evidence" if missing else "auto_draft")
                self.assertEqual(view.scores.practical, expected)
                self.assertEqual(view.missing_evidence, absent)
                markdown, sections = log_draft(row.ended_at, row.practical_score, report_evidence(row))
                self.assertIn("证据不足，待教师复核。" if missing else "实战分：0.00", markdown)
                self.assertEqual(sections["missing_evidence"], absent)
                old = snapshot(row)
                comment = SUPPLEMENT if missing else REVIEW
                manual, practical = request_scores(0 if missing else None, comment)
                with self.assertRaises(ValueError):
                    score_review(old, manual, None if missing else ZERO, comment)
                new = score_review(old, manual, practical, comment)
                self.assertEqual(new["scores"]["practical"], ZERO)
                self.assertEqual(new["weighted_total"], ZERO)
                fields = dict(vars(row), version=2, status="confirmed", comment_text=comment,
                              confirmed_at=NOW, evaluator_teacher_id="teacher", weighted_total=new["weighted_total"])
                fields.update({key + "_score": value for key, value in new["scores"].items()})
                confirmed = SimpleNamespace(**fields, _mapping=fields)
                check_review_header(confirmed)
                revision = SimpleNamespace(revision_id="rev_" + "0" * 26, revision_kind="initial_review",
                                           teacher_id="teacher", created_at=NOW, reason=None,
                                           prior=encode(old), final=encode(new))
                before = check_review_revisions(confirmed, [revision])
                self.assertEqual(_project(before), view)
                refs = confirmed.evidence_refs
                final = _view(confirmed, refs, refs["missing_items"])
                self.assertEqual((final.status, final.version), ("confirmed", 2))
                self.assertEqual((final.scores.practical, final.weighted_total), (0, 0))
                self.assertEqual(final.missing_evidence, absent)
                self.check_frozen_report(before, markdown, sections)
                for revisions in ([], [revision, revision]):
                    with self.assertRaises(ValueError):
                        check_review_revisions(confirmed, revisions)
                for bad in (False, None, 1, Decimal("0.001")):
                    revision.final = encode(dict(new, scores=dict(new["scores"], practical=bad)))
                    with self.assertRaises(ValueError):
                        check_review_revisions(confirmed, [revision])

    def check_frozen_report(self, before, markdown, sections):
        rid = "rpt_" + "0" * 26
        report = SimpleNamespace(report_id=rid, session_id="s", evaluation_id="e", status="student_confirmed",
                                 markdown_text=markdown, sections_json=sections)
        task = SimpleNamespace(task_id="tsk_" + "0" * 26, session_id="s", status="succeeded",
                               agent_kind="reporter", task_kind="report_draft", priority=5, max_attempts=2,
                               timeout_seconds=30, idempotency_key="log-report:s", output_json={"report_id": rid},
                               input_json=dict(session_id="s", evaluation_id="e", report_id=rid, report_version=1))
        check_report_content(before, report, task)
        if before.practical_score is None:
            report.markdown_text = log_draft(before.ended_at, ZERO, report_evidence(before))[0]
            with self.assertRaises(ValueError):
                check_report_content(before, report, task)

    def test_supplement_must_be_exact_before_float_rounding(self):
        for value in (False, "0", Decimal("0.0001"), Decimal("0.0100000000000000001")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                request_scores(value, SUPPLEMENT)
        self.assertEqual(request_scores(Decimal("0.01"), SUPPLEMENT)[1], Decimal("0.01"))
