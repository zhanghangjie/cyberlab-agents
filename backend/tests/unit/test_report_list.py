"""§3.3.16: offline ASGI, OpenAPI and PostgreSQL statement checks."""
import unittest
from base64 import urlsafe_b64encode
from datetime import UTC, datetime

import httpx
from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.reports import _report_boundary
from cyberlab.common.db.repositories.report_read import _report_keys, _session_scope
from cyberlab.domain.auth.models import UserView
from cyberlab.main_api import create_app

NOW = datetime(2026, 1, 2, tzinfo=UTC)


class ReportListTests(unittest.IsolatedAsyncioTestCase):
    async def test_unauthenticated_without_transaction(self):
        calls = []

        def reject(session, transaction):
            calls.append(True)
            raise AssertionError("Unexpected database transaction")

        transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
        event.listen(Session, "after_transaction_create", reject)
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1/") as client:
                for path in ("reports", "sessions/s/report"):
                    reply = await client.get(path)
                    self.assertEqual((reply.status_code, reply.json()["error"]["code"]), (401, "UNAUTHENTICATED"))
        finally:
            event.remove(Session, "after_transaction_create", reject)
        self.assertFalse(calls)

    def test_contract_and_cursor(self):
        spec = create_app().openapi()
        op = spec["paths"]["/api/v1/reports"]["get"]
        params = {p["name"]: p["schema"] for p in op["parameters"]}
        self.assertEqual(set(params), {"class_id", "student_id", "session_id", "status", "from", "to", "limit", "cursor"})
        self.assertEqual([params["limit"][k] for k in ("minimum", "maximum", "default")], [1, 100, 20])
        ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        page = spec["components"]["schemas"][ref.split("/")[-1]]
        self.assertEqual(page["properties"]["items"]["items"]["$ref"], "#/components/schemas/ReportView")
        stamp = ":2026-01-02T08:00:00+08:00"
        self.assertEqual(_report_boundary(urlsafe_b64encode((stamp+"|r").encode()).decode()), (NOW, "r"))
        for key in (stamp+"|", stamp+"|r|x", stamp+"|r\0", ":2026-01-02T00:00|r", "bad"):
            with self.assertRaises((ValueError, PlatformError)):
                _report_boundary(urlsafe_b64encode(key.encode()).decode())

    def test_authorized_report_keys(self):
        actor = UserView(user_id="t", username="t", display_name="T", role="teacher", status="active",
                         auth_provider="local", must_change_password=False, email=None, student_no=None,
                         created_at=NOW, last_login_at=None)
        with self.assertRaises(PermissionError):
            _session_scope(actor.model_copy(update={"role": "student"}))
        self.assertNotRegex(str(_session_scope(actor)), "evaluations|reports|sessions.status")
        query = _report_keys(actor, class_id="a", session_id="s", student_id="u", status="draft",
                             start=NOW, end=NOW, after=(NOW, "r"), limit=20)
        sql = str(query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
        for part in ("classes.teacher_id = 't'", "scenarios.kind = 'log_analysis'", "sessions.status = 'completed'",
                     "assignments.class_id = sessions.class_id", "scenarios.version = sessions.scenario_version",
                     "reports.status = 'student_confirmed'", "reports.status = 'draft'", "sessions.session_id = 's'",
                     "reports.student_id = sessions.student_id", "reports.evaluation_id = evaluations.evaluation_id",
                     "sessions.class_id = 'a'", "sessions.student_id = 'u'", "reports.created_at >=", "reports.created_at <=",
                     "(reports.created_at, reports.report_id) <", "ORDER BY reports.created_at DESC, reports.report_id DESC LIMIT 21"):
            self.assertIn(part, " ".join(sql.split()))
