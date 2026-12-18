"""US-009/013/014: current class ownership versus historical review identity."""
import unittest
from types import SimpleNamespace as Row

from sqlalchemy.dialects import postgresql

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.evaluations import evaluation_detail, session_evaluation
from cyberlab.api.v1.reports import get_report
from cyberlab.api.v1.sessions import session_detail
from test_evaluation_page_consistency import USER, Results, detail_results, sample
from test_session_detail import ROW

NEW = Row(role="teacher", user_id="new")
OWNER = Row(role="student", user_id="u")
OTHER = Row(role="student", user_id="other")
ADMIN = Row(role="admin", user_id="admin")
READS = ((session_evaluation, "s2"), (evaluation_detail, "e2"), (get_report, "s2"))


class SessionResult:
    """Single statement result. The SQL scope is checked separately from its projection."""
    def __init__(self, row):
        self.row = row
        self.statements = []

    async def execute(self, stmt):
        self.statements.append(stmt)
        return Row(mappings=lambda: Row(one_or_none=lambda: self.row))


class HistoryScopeTests(unittest.IsolatedAsyncioTestCase):
    async def rejected(self, read, key, user, db, status, queries=1):
        with self.assertRaises(PlatformError) as error:
            await read(key, user, db)
        codes = {403: "FORBIDDEN", 404: "NOT_FOUND", 500: "INTERNAL_ERROR"}
        exc = error.exception
        self.assertEqual((exc.status_code, exc.code, exc.details), (status, codes[status], {}))
        self.assertNotIn("private-probe", exc.message)
        self.assertEqual(len(db.statements), queries)

    async def test_session_statement_rechecks_actor_and_current_teacher(self):
        for actor in (USER, NEW, OWNER, ADMIN):
            # No active unchanged actor row. Even an old admin must not receive a 404.
            db = SessionResult(None)
            await self.rejected(session_detail, "s", actor, db, 403)
            query = db.statements[0].compile(dialect=postgresql.dialect(),
                                             compile_kwargs={"literal_binds": True})
            sql = " ".join(str(query).split())
            for condition in ("users.status = 'active'", "users.must_change_password IS false",
                              f"users.user_id = '{actor.user_id}'", f"users.role = '{actor.role}'"):
                self.assertIn(condition, sql)
            if actor.role == "teacher":
                self.assertIn(f"classes.teacher_id = '{actor.user_id}'", sql)
                self.assertIn("classes.class_id = sessions.class_id", sql)
            if actor is OWNER:
                self.assertIn("sessions.student_id = 'u'", sql)
            self.assertNotIn("class_members", sql)
            await self.rejected(session_detail, "s", actor, SessionResult({"session_id": None}),
                                404 if actor is ADMIN else 403)
        result = await session_detail("s", NEW, SessionResult({k: v for k, v in ROW.items()
                                                               if k != "score_summary"}))
        self.assertIsNone(result.session.score_summary)
        self.assertIsNone(result.sandbox)

    async def test_transfer_preserves_original_review_and_frozen_report(self):
        for reviewed in (False, True):
            entry = sample("2", reviewed)
            entry.task.requester_id = USER.user_id
            for read, key in READS:
                def source():
                    return detail_results(entry) if reviewed else Results([entry.row], [entry.report], [entry.task])

                entry.row.teacher_id = USER.user_id
                original = await read(key, USER, source())
                await self.rejected(read, key, NEW, source(), 403)
                entry.row.teacher_id = NEW.user_id
                for actor in (USER, OTHER):
                    await self.rejected(read, key, actor, source(), 403)
                for actor in (NEW, OWNER, ADMIN):
                    db = source()
                    current = await read(key, actor, db)
                    self.assertEqual(current, original)
                    sql = str(db.statements[0])
                    self.assertIn("classes.teacher_id", sql)
                    self.assertNotIn("class_members", sql)
                    if reviewed and read is not get_report:
                        self.assertEqual(current.evaluator_teacher_id, USER.user_id)
                    if read is get_report:
                        self.assertEqual(current.markdown_text, entry.report.markdown_text)

    async def test_scope_precedes_private_content_validation(self):
        entry = sample("2", True)
        entry.row.teacher_id = NEW.user_id
        entry.report.markdown_text = "private-probe"
        entry.report.student_id = OTHER.user_id
        for read, key in READS:
            await self.rejected(read, key, USER, detail_results(entry), 403)
            for actor in (OWNER, NEW, ADMIN):
                status = 500 if actor is ADMIN else 403
                await self.rejected(read, key, actor, detail_results(entry), status, 2)
                entry.row.linked = False
                await self.rejected(read, key, actor, detail_results(entry), status)
                entry.row.linked = True
                await self.rejected(read, key, actor, Results([None]), 404 if actor is ADMIN else 403)
