"""§3.3.15: compile real routes and PostgreSQL statements without starting the app."""
import unittest
from base64 import urlsafe_b64encode
from datetime import datetime, timezone

import httpx
from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.evaluations import _evaluation_boundary
from cyberlab.common.db.repositories.evaluation_read import _class_evaluation_keys
from cyberlab.domain.auth.models import UserView
from cyberlab.main_api import create_app

NOW = datetime(2026, 1, 2, tzinfo=timezone.utc)


class EvaluationListTests(unittest.IsolatedAsyncioTestCase):
    async def test_no_credentials_no_transaction(self):
        transactions = []

        def reject(session, transaction):
            transactions.append(True)
            raise AssertionError("Unexpected database transaction")

        transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
        event.listen(Session, "after_transaction_create", reject)
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://test/api/v1/") as client:
                for path in ("classes/a/evaluations", "sessions/s/evaluation", "evaluations/e"):
                    reply = await client.get(path)
                    self.assertEqual((reply.status_code, reply.json()["error"]["code"]), (401, "UNAUTHENTICATED"), path)
        finally:
            event.remove(Session, "after_transaction_create", reject)
        self.assertEqual(transactions, [])

    def test_openapi(self):
        spec = create_app().openapi()
        op = spec["paths"]["/api/v1/classes/{class_id}/evaluations"]["get"]
        params = {p["name"]: p["schema"] for p in op["parameters"]}
        self.assertEqual(set(params), {"class_id", "status", "student_id", "from", "to", "limit", "cursor"})
        self.assertEqual([params["limit"][k] for k in ("minimum", "maximum", "default")], [1, 100, 20])
        ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        page = spec["components"]["schemas"][ref.split("/")[-1]]
        self.assertEqual(set(page["required"]), {"items", "next_cursor"})
        self.assertEqual(page["properties"]["items"]["items"]["$ref"], "#/components/schemas/EvaluationView")

    def test_cursor(self):
        time = "2026-01-02T08:00:00+08:00"
        cursor = urlsafe_b64encode(f":{time}|e".encode()).decode()
        self.assertEqual(_evaluation_boundary(cursor), (NOW, "e"))
        self.assertIsNone(_evaluation_boundary(None))
        for raw in (time+"|e", ":"+time+"|", ":"+time+"|e|x", ":2026-01-02T00:00|e", ":"+time+"|e\0"):
            with self.assertRaises((ValueError, PlatformError)):
                _evaluation_boundary(urlsafe_b64encode(raw.encode()).decode())
        with self.assertRaises(PlatformError):
            _evaluation_boundary("!")

    def test_authorized_keys_only(self):
        def query(role):
            actor = UserView(user_id="t", username="t", role=role, status="active", display_name="T",
                             auth_provider="local", must_change_password=False, student_no=None, email=None,
                             created_at=NOW, last_login_at=None)
            stmt = _class_evaluation_keys(actor, "a", status="confirmed", student_id="s",
                                          start=NOW, end=NOW, after=(NOW, "e"), limit=20)
            sql = stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
            return " ".join(str(sql).split())
        with self.assertRaises(PermissionError):
            query("student")
        for role in ("admin", "teacher"):
            sql = query(role)
            self.assertEqual("classes.teacher_id = 't'" in sql, role == "teacher")
            self.assertTrue(sql.startswith("SELECT evaluations.evaluation_id FROM evaluations "))
            for fragment in ("sessions.class_id = 'a'", "sessions.status = 'completed'",
                             "scenarios.kind = 'log_analysis'", "scenarios.version = sessions.scenario_version",
                             "assignments.class_id = sessions.class_id", "assignments.scenario_id = sessions.scenario_id",
                             "sessions.session_id = evaluations.session_id", "evaluations.student_id = sessions.student_id",
                             "evaluations.status IN ('auto_draft', 'missing_evidence', 'confirmed')",
                             "sessions.student_id = 's'", "evaluations.status = 'confirmed'",
                             "evaluations.created_at >=", "evaluations.created_at <=",
                             "(evaluations.created_at, evaluations.evaluation_id) <",
                             "ORDER BY evaluations.created_at DESC, evaluations.evaluation_id DESC LIMIT 21"):
                self.assertIn(fragment, sql)
