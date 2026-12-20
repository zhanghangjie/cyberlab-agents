"""R-132, US-013/014/026, §3.3.13/15/16: identical v2 zeros with different frozen reports."""
import unittest
from types import SimpleNamespace as Row

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.evaluations import class_evaluations, evaluation_detail
from cyberlab.api.v1.reports import confirmed_reports, get_report
from cyberlab.common.config.codec import encode
from cyberlab.common.db.repositories.reports import report_evidence
from cyberlab.common.report_template import log_draft
from cyberlab.common.review_scores import score_review, snapshot
from test_evaluation_page_consistency import USER, Results, detail_results, sample
from test_evaluation_zero import EMPTY, NOW, REVIEW, SUPPLEMENT, TRUTH, draft, request_scores
from test_report_page_consistency import key


def reviewed(digit, missing):
    # Both v1 records lack only the timeline. The minimum determines whether a score exists.
    entry = sample(digit)
    row = entry.row
    if missing:
        row = draft(TRUTH, EMPTY, 3)
        row.session_id, row.evaluation_id = entry.row.session_id, entry.row.evaluation_id
        row.teacher_id, row.linked, row.kind = USER.user_id, True, "log_analysis"
        entry.report.markdown_text, entry.report.sections_json = log_draft(
            NOW, row.practical_score, report_evidence(row))
    old = snapshot(row)
    comment = SUPPLEMENT if missing else REVIEW
    new = score_review(old, *request_scores(0 if missing else None, comment), comment)
    fields = dict(vars(row), version=2, status="confirmed", comment_text=comment,
                  confirmed_at=NOW, evaluator_teacher_id=USER.user_id, weighted_total=new["weighted_total"])
    fields.update({k + "_score": v for k, v in new["scores"].items()})
    entry.row = Row(**fields, _mapping=fields)
    entry.revision = Row(evaluation_id=row.evaluation_id, revision_id="rev_" + digit * 26,
                         revision_kind="initial_review", teacher_id=USER.user_id, created_at=NOW,
                         reason=None, prior=encode(old), final=encode(new))
    return entry


class ReviewedZeroPages(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.entries = reviewed("3", missing=False), reviewed("2", missing=True)

    async def page(self, reports):
        a, b = self.entries
        # Return unordered supporting records in reverse key order, including both revisions.
        prefix = ([key(a), key(b)], [b.row, a.row]) if reports else (
            [Row(class_id="c")], ["e3", "e2"], [a.row, b.row])
        db = Results(*prefix, [b.report, a.report], [b.revision, a.revision], [b.task, a.task], [b.event, a.event])
        try:
            if reports:
                return await confirmed_reports(USER, db, from_time=None, limit=2)
            return await class_evaluations("c", USER, db, from_time=None, limit=2)
        finally:
            self.assertEqual(len(db.statements), db.expected_count)
            self.assertEqual(db.responses, [])
            self.assertTrue(all(stmt.is_select for stmt in db.statements))

    async def test_reviewed_zeros_preserve_distinct_v1_reports(self):
        def frozen(report):
            return (report.report_id, report.session_id, report.evaluation_id, report.student_id,
                    report.version, report.markdown_text)

        originals = tuple(frozen(entry.report) for entry in self.entries)
        grades = await self.page(reports=False)
        reports = await self.page(reports=True)
        self.assertEqual([item.evaluation_id for item in grades.items], ["e3", "e2"])
        self.assertEqual([item.evaluation_id for item in reports.items], ["e3", "e2"])
        self.assertEqual([item.comment_text for item in grades.items], [REVIEW, SUPPLEMENT])
        for entry, grade, report in zip(self.entries, grades.items, reports.items, strict=True):
            self.assertEqual(grade, await evaluation_detail(entry.row.evaluation_id, USER, detail_results(entry)))
            self.assertEqual(report, await get_report(entry.row.session_id, USER, detail_results(entry)))
            self.assertEqual((grade.status, grade.version, grade.scores.practical, grade.weighted_total),
                             ("confirmed", 2, 0, 0))
            self.assertEqual((report.report_status, report.version), ("student_confirmed", 1))
            self.assertEqual(grade.missing_evidence, ["timeline"])
            self.assertEqual(report.missing_evidence, ["timeline"])
        self.assertEqual(tuple(map(frozen, reports.items)), originals)
        self.assertEqual(tuple(frozen(entry.report) for entry in self.entries), originals)
        zero, missing = reports.items
        self.assertIn("实战分：0.00", zero.markdown_text)
        self.assertNotIn("证据不足，待教师复核。", zero.markdown_text)
        self.assertIn("证据不足，待教师复核。", missing.markdown_text)
        self.assertNotIn("实战分：0.00", missing.markdown_text)

    async def test_wrong_original_text_rejects_whole_pages(self):
        a, b = (entry.report for entry in self.entries)
        zero, missing = a.markdown_text, b.markdown_text
        self.assertNotEqual(zero, missing)
        for swapped in (False, True):
            # First corrupt just the second item; then exchange the two frozen bodies.
            a.markdown_text, b.markdown_text = (missing if swapped else zero), zero
            for reports in (False, True):
                with self.subTest(reports=reports, swapped=swapped):
                    with self.assertRaises(PlatformError) as caught:
                        await self.page(reports)
                    error = caught.exception
                    self.assertEqual((error.status_code, error.code, error.message, error.details),
                                     (500, "INTERNAL_ERROR", "Internal server error", {}))
