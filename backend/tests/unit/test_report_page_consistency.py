"""US-014 §3.3.16. Mixed histories use the frozen report, even after a supplement."""
import unittest
from types import SimpleNamespace as Row

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.reports import _report_boundary, confirmed_reports, get_report
from test_evaluation_page_consistency import NOW, USER, Results, detail_results, sample


def key(entry):
    return Row(report_id=entry.report.report_id, evaluation_id=entry.row.evaluation_id)


def mixed(a, b, *extra):
    # Deliberately reverse unordered SQL results relative to the ordered candidate keys.
    return Results([key(a), key(b), *extra], [b.row, a.row], [b.report, a.report], [b.revision],
                   [b.task, a.task], [b.event, a.event])


class ReportPageTests(unittest.IsolatedAsyncioTestCase):
    async def page(self, db, cursor=None):
        try:
            return await confirmed_reports(USER, db, from_time=None, limit=2, cursor=cursor)
        finally:
            self.assertEqual(len(db.statements), db.expected_count)
            self.assertEqual(db.responses, [])

    async def rejected(self, db, cursor=None):
        with self.assertRaises(PlatformError) as caught:
            await self.page(db, cursor)
        error = caught.exception
        self.assertEqual((error.status_code, error.code, error.message, error.details),
                         (500, "INTERNAL_ERROR", "Internal server error", {}))

    async def test_frozen_details_in_page_order_and_probe_exclusion(self):
        a, b, c = sample("3"), sample("2", True), sample("1")
        db = mixed(a, b, key(c))
        page = await self.page(db)
        self.assertIn(["e3", "e2"], db.statements[1].compile().params.values())
        self.assertIn(["s3", "s2"], db.statements[2].compile().params.values())
        self.assertIn([a.report.report_id, b.report.report_id], db.statements[5].compile().params.values())
        self.assertEqual(_report_boundary(page.next_cursor), (NOW, b.report.report_id))
        details = [await get_report("s3", USER, Results([a.row], [a.report], [a.task])),
                   await get_report("s2", USER, detail_results(b))]
        self.assertEqual(page.items, details)
        self.assertEqual([r.missing_evidence for r in page.items], [["timeline"], ["submission"]])
        self.assertIn("实战分：0.00", page.items[0].markdown_text)
        self.assertIn("证据不足，待教师复核。", page.items[1].markdown_text)
        self.assertNotIn("25.00", page.items[1].markdown_text)

        def tail():
            return Results([key(c)], [c.row], [c.report], [c.task], [c.event])

        last = tail()
        result = await self.page(last, page.next_cursor)
        self.assertIsNone(result.next_cursor)
        self.assertEqual([r.report_id for r in result.items], [c.report.report_id])
        query = last.statements[0].compile()
        self.assertIn("(reports.created_at, reports.report_id) <", str(query))
        self.assertIn(NOW, query.params.values())
        self.assertIn(b.report.report_id, query.params.values())
        c.report.markdown_text = "private-probe"
        self.assertEqual(await self.page(mixed(a, b, key(c))), page)
        await self.rejected(tail(), page.next_cursor)

    async def test_confirmation_damage_rejects_entire_mixed_page(self):
        a, b = sample("3"), sample("2", True)
        for target, other in ((a, b), (b, a)):
            event = target.event
            for events in ([other.event], [other.event, event, event],
                           [other.event, event._replace(actor="private-probe")],
                           [other.event, event._replace(payload_json=dict(event.payload_json, version=True))]):
                with self.subTest(session=target.row.session_id, count=len(events)):
                    db = mixed(a, b)
                    db.responses[-1] = events
                    await self.rejected(db)

    async def test_another_version_outside_filter_rejects_page(self):
        a, b = sample("3"), sample("2", True)
        draft = Row(**dict(vars(b.report), report_id="rpt_" + "1" * 26, status="draft", version=2))
        db = Results([key(a), key(b)], [b.row, a.row], [a.report, draft, b.report])
        await self.rejected(db)
        query = str(db.statements[2].compile()).split("WHERE")[-1]
        self.assertIn("reports.session_id IN", query)
        self.assertNotIn("reports.status", query)
        self.assertNotIn("reports.version", query)
