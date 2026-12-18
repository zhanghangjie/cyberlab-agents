"""§3.3.14 offline model, route and SQL checks. No database or application startup."""
import re
import unittest
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from cyberlab.api.schemas.sessions import SandboxView, SessionDetailView, SessionView
from cyberlab.common.db.repositories.sessions import _session_detail_query
from cyberlab.domain.auth.models import UserView
from cyberlab.main_api import create_app


NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
ROW = dict(session_id="s", student_id="u", class_id="c", assignment_id="a", scenario_id="p",
           scenario_version=1, attempt_no=1, status="active", end_reason=None, started_at=NOW,
           ended_at=None, last_heartbeat_at=None, created_at=NOW, score_summary=None)


class SessionDetailTests(unittest.TestCase):
    def test_openapi(self):
        spec = create_app().openapi()
        op = spec["paths"]["/api/v1/sessions/{session_id}"]["get"]
        schema = op["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertEqual(schema["$ref"], "#/components/schemas/SessionDetailView")
        detail = spec["components"]["schemas"]["SessionDetailView"]
        self.assertEqual(set(detail["properties"]), {"session", "sandbox"})
        self.assertEqual(set(detail["required"]), {"session", "sandbox"})

    def test_projection(self):
        session = SessionView(**ROW)
        detail = SessionDetailView(session=session, sandbox=None)
        self.assertEqual(detail.model_dump(), {"session": ROW, "sandbox": None})
        sandbox = SandboxView(sandbox_id="b", session_id="s", sandbox_kind="range", student_id="u",
                              scenario_id="p", state="failed", container_id=None, image_ref="fixture",
                              network_name="fixture", endpoint=None, lease_expires_at=None,
                              last_heartbeat_at=None, started_at=None, destroyed_at=None,
                              error_code=None, events_emitted=[], created_at=NOW)
        for bad in (dict(session=session), dict(session=session, sandbox=sandbox),
                    dict(session=session, sandbox=None, task=None),
                    dict(session=dict(ROW, score_summary={}), sandbox=None),
                    dict(session=dict(ROW, client_request_digest="hidden"), sandbox=None)):
            with self.assertRaises(ValidationError):
                SessionDetailView.model_validate(bad)

    def test_statement_scope_and_projection(self):
        for role in ("student", "teacher", "admin"):
            actor = UserView(user_id="actor", role=role, status="active", username="actor",
                             display_name="Actor", student_no=None, email=None, auth_provider="local",
                             must_change_password=False, created_at=NOW, last_login_at=None)
            stmt = _session_detail_query(actor, "target")
            sql = str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
            sql = " ".join(sql.split())
            self.assertEqual(set(stmt.selected_columns.keys()), set(ROW) - {"score_summary"})
            self.assertNotRegex(sql, r"digest|score_summary|\*|FOR UPDATE|\bOR\b")
            self.assertIn("users LEFT OUTER JOIN sessions ON sessions.session_id = 'target'", sql)
            self.assertIn("users.user_id = 'actor'", sql)
            self.assertIn(f"users.role = '{role}'", sql)
            self.assertIn("users.status = 'active'", sql)
            self.assertIn("users.must_change_password IS false", sql)
            tables = {"users", "sessions"}
            if role != "admin":
                tables.add("assignments")
                for key in ("assignment_id", "class_id", "scenario_id"):
                    self.assertIn(f"assignments.{key} = sessions.{key}", sql)
            if role == "teacher":
                tables.add("classes")
                self.assertIn("classes.class_id = sessions.class_id", sql)
                self.assertIn("classes.teacher_id = 'actor'", sql)
            if role == "student":
                self.assertIn("sessions.student_id = 'actor'", sql)
            self.assertEqual(set(re.findall(r"\b(?:FROM|JOIN) (\w+)", sql)), tables)
