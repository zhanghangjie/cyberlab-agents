"""US-013 §3.3.15. Synthetic SQL results exercise real page and detail readers."""
import unittest
from collections import namedtuple
from types import SimpleNamespace as Row

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.common.config.codec import decode
from cyberlab.api.v1.evaluations import _evaluation_boundary, class_evaluations, evaluation_detail
from test_evaluation_zero import (
    EMPTY, FULL, NOW, SUPPLEMENT, TRUTH, draft, encode, log_draft, report_evidence, request_scores,
    score_review, snapshot,
)

USER = Row(role="teacher", user_id="teacher")
Event = namedtuple("Event", "kind aggregate_id session actor visibility payload_json")


class Results:
    """Record statements separately so broad route error handling cannot hide a wrong query."""
    def __init__(self, *responses):
        self.responses = list(responses)
        self.statements = []
        self.expected_count = len(responses)

    async def execute(self, statement, params=None):
        self.statements.append(statement)
        values = self.responses.pop(0)
        return Row(all=lambda: values, one_or_none=lambda: values[0])

    scalars = execute

    async def scalar(self, statement):
        return (await self.execute(statement)).one_or_none()

    async def get(self, model, key):
        return await self.scalar(key)


def sample(digit, reviewed=False):
    sid, eid = "s" + digit, "e" + digit
    rid = "rpt_" + digit * 26
    row = draft(FULL, None, 2) if reviewed else draft(TRUTH, EMPTY, 2)
    row.session_id, row.evaluation_id = sid, eid
    row.teacher_id, row.linked, row.kind = USER.user_id, True, "log_analysis"
    text, sections = log_draft(NOW, row.practical_score, report_evidence(row))
    report = Row(report_id=rid, session_id=sid, evaluation_id=eid, student_id="u", version=1,
                 status="student_confirmed", created_at=NOW, markdown_text=text, sections_json=sections,
                 student_notes=None, teacher_comment=None, archived_at=None)
    task = Row(task_id="tsk_" + digit * 26, session_id=sid, status="succeeded",
               agent_kind="reporter", task_kind="report_draft", priority=5, max_attempts=2,
               timeout_seconds=30, idempotency_key="log-report:" + sid, output_json={"report_id": rid},
               input_json=dict(session_id=sid, evaluation_id=eid, report_id=rid, report_version=1))
    event = Event("report", rid, sid, "u", "teacher", dict(report_id=rid, version=1))
    revision = None
    if reviewed:
        old = snapshot(row)
        new = score_review(old, *request_scores(25, SUPPLEMENT), SUPPLEMENT)
        fields = dict(vars(row), version=2, status="confirmed", comment_text=SUPPLEMENT,
                      confirmed_at=NOW, evaluator_teacher_id=USER.user_id, weighted_total=new["weighted_total"])
        fields.update({key + "_score": value for key, value in new["scores"].items()})
        row = Row(**fields, _mapping=fields)
        revision = Row(evaluation_id=eid, revision_id="rev_" + digit * 26, revision_kind="initial_review",
                       teacher_id=USER.user_id, created_at=NOW, reason=None, prior=encode(old), final=encode(new))
    return Row(row=row, report=report, task=task, event=event, revision=revision)


def detail_results(entry):
    return Results([entry.row], [entry.report], [entry.revision], [entry.task], [entry.event])


class EvaluationPageTests(unittest.IsolatedAsyncioTestCase):
    async def test_mixed_page_matches_details_and_excludes_probe(self):
        a, b = sample("3"), sample("2", True)
        db = Results([Row(class_id="c")], ["e3", "e2", "e1"], [a.row, b.row],
                     [b.report], [b.revision], [b.task], [b.event])
        page = await class_evaluations("c", USER, db, from_time=None, limit=2)
        self.assertEqual(len(db.statements), db.expected_count)
        self.assertIn(["e3", "e2"], db.statements[2].compile().params.values())
        self.assertIn(["e2"], db.statements[4].compile().params.values())
        self.assertEqual(_evaluation_boundary(page.next_cursor), (NOW, "e2"))
        details = [await evaluation_detail("e3", USER, Results([a.row])),
                   await evaluation_detail("e2", USER, detail_results(b))]
        self.assertEqual(page.items, details)
        self.assertEqual([(v.version, v.scores.practical, v.missing_evidence) for v in page.items],
                         [(1, 0, ["timeline"]), (2, 25, ["submission"])])

        damaged = sample("1").row
        damaged.comment_text = "private-probe"
        next_db = Results([Row(class_id="c")], ["e1"], [damaged])
        await self.reject(next_db, page.next_cursor)
        query = next_db.statements[1].compile()
        self.assertIn("(evaluations.created_at, evaluations.evaluation_id) <", str(query))
        self.assertIn(NOW, query.params.values())
        self.assertIn("e2", query.params.values())

    async def test_corrupt_second_revision_rejects_whole_page(self):
        a, b = sample("3"), sample("2", True)
        altered = decode(b.revision.final)
        altered["scores"]["practical"] = 26
        b.revision.final = encode(altered)
        db = Results([Row(class_id="c")], ["e3", "e2"], [a.row, b.row], [b.report], [b.revision])
        await self.reject(db, None)

    async def reject(self, db, cursor):
        with self.assertRaises(PlatformError) as caught:
            await class_evaluations("c", USER, db, limit=2, cursor=cursor, from_time=None)
        error = caught.exception
        self.assertEqual((error.status_code, error.code, error.message, error.details),
                         (500, "INTERNAL_ERROR", "Internal server error", {}))
        self.assertEqual(len(db.statements), db.expected_count)
