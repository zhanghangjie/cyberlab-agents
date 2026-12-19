"""R-117, phase2 §3.3.19: offline history authorization and projection checks."""
import unittest
from base64 import urlsafe_b64encode
from datetime import UTC, datetime

import httpx
from sqlalchemy import event
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from cyberlab.db.models.events import Event
from cyberlab.domain.auth.models import UserView
from cyberlab.main_api import create_app

NOW = datetime(2026, 1, 2, tzinfo=UTC)


def _sql(role, sid=None, kind=None, visibility=None):
    from cyberlab.common.db.repositories.event_read import _event_query

    user = UserView(user_id="u", username="u", display_name="U", role=role, status="active",
                    auth_provider="local", must_change_password=False, email=None, student_no=None,
                    created_at=NOW, last_login_at=None)
    query = _event_query(user, session_id=sid, event_type=kind, visibility=visibility, after=8, limit=20)
    sql = str(query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))
    return " ".join(sql.split())


class EventHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def test_unauthenticated_without_transaction(self):
        calls = []

        def reject(session, transaction):
            calls.append(True)
            raise AssertionError("Unexpected database transaction")

        transport = httpx.ASGITransport(app=create_app(), raise_app_exceptions=False)
        event.listen(Session, "after_transaction_create", reject)
        try:
            async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                reply = await client.get("/api/v1/events")
                self.assertEqual(reply.status_code, 401)
                self.assertEqual(reply.json()["error"]["code"], "UNAUTHENTICATED")
        finally:
            event.remove(Session, "after_transaction_create", reject)
        self.assertFalse(calls)

    def test_contract(self):
        spec = create_app().openapi()
        op = spec["paths"]["/api/v1/events"]["get"]
        params = {p["name"]: p["schema"] for p in op["parameters"]}
        self.assertEqual(set(params), {"session_id", "event_type", "visibility", "after_seq", "cursor", "limit"})
        self.assertEqual([params["limit"][k] for k in ("minimum", "maximum", "default")], [1, 100, 20])
        self.assertTrue({"400", "401", "403", "500"} <= op["responses"].keys())
        ref = op["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]
        page = spec["components"]["schemas"][ref.split("/")[-1]]
        self.assertEqual(page["properties"]["items"]["items"]["$ref"], "#/components/schemas/EventView")

    def test_boundary(self):
        from cyberlab.api.middleware.errors import PlatformError
        from cyberlab.api.v1.events import _event_boundary

        self.assertEqual(_event_boundary("000", None), 0)
        self.assertEqual(_event_boundary("2", "Ojk="), 9)
        self.assertEqual(_event_boundary("10", "Ojk="), 10)
        self.assertEqual(_event_boundary(str(2**63 - 1), None), 2**63 - 1)
        for raw in ("", "+1", " 0", "-1", "１", "0" * 20, str(2**63)):
            with self.subTest(raw=raw), self.assertRaises((ValueError, PlatformError)):
                _event_boundary(raw, None)
        keys = (":0", ":01", ":１", ":+1", "9", ":" + str(2**63))
        for token in ["", "Ojk", "Ojl="] + [urlsafe_b64encode(k.encode()).decode() for k in keys]:
            with self.subTest(token=token), self.assertRaises((ValueError, PlatformError)):
                _event_boundary("0", token)

    def test_sql_scope_and_intersection(self):
        student = _sql("student", "s", "session.started", "admin")
        for part in ("sessions.student_id = 'u'", "session_id = 's'", "events.event_type = 'session.started'",
                     "events.visibility = 'admin'", "'student'", "events.seq > 8", "ORDER BY events.seq", "LIMIT 21"):
            self.assertIn(part, student)
        self.assertNotRegex(student, r"events.actor_id =|events.session_id IS NULL|events.seq DESC")
        teacher = _sql("teacher")
        for part in ("classes.teacher_id = 'u'", "sessions.class_id", "events.visibility", "'teacher'", "'student'"):
            self.assertIn(part, teacher)
        self.assertNotRegex(teacher, r"'admin'|events.session_id IS NULL|class_members|classes.status")
        admin = _sql("admin")
        for part in ("events.actor_id IS NOT NULL", "events.session_id IS NULL", "events.visibility = 'admin'",
                     "class.admin_mutation", "user.admin_mutation", "weight.admin_mutation", "system.config_updated",
                     "system.config_revision", "assignment.mutation", "weight_config", "system_config"):
            self.assertIn(part, admin)
        self.assertNotIn("events.session_id IS NULL", _sql("admin", "s"))

    def test_projection(self):
        from cyberlab.common.db.repositories.event_read import _project

        row = dict(event_id="e", seq=9, event_type="session.started", aggregate_type="session", aggregate_id="s",
                   session_id="s", actor_id="u", visibility="student", created_at=NOW)
        data = dict(session_id="s", assignment_id="a", scenario_id="c", scenario_kind="log_analysis", attempt_no=1)
        original = Event(**row, payload_json=dict(data, extension="omit"))
        self.assertEqual(_project(original).payload_json, data)
        self.assertIn("extension", original.payload_json)
        for change in (dict(event_type="unknown"), dict(aggregate_id="x"), dict(session_id="x"),
                       dict(payload_json=dict(data, attempt_no=True)), dict(payload_json={})):
            with self.subTest(change=change), self.assertRaises(ValueError):
                _project(Event(**(row | dict(payload_json=data) | change)))
        with self.assertRaises(ValueError):
            masked = row | dict(event_type="policy.masked", aggregate_id="p", aggregate_type="policy_event")
            _project(Event(**masked, payload_json=dict(policy_event_id="p", stage="post", rule_category="test")))
        config = row | dict(session_id=None, aggregate_type="system_config", visibility="admin")
        with self.assertRaises(ValueError):
            _project(Event(**(config | dict(event_type="system.config_revision", aggregate_id="evaluation.web_weights")),
                           payload_json=dict(version=1, previous=["invalid"], restored_from=None)))
        with self.assertRaises(ValueError):
            key = "sandbox.lease_ttl_seconds"
            _project(Event(**(config | dict(event_type="system.config_updated", aggregate_id=key)),
                           payload_json=dict(config_key=key, updated_by="other", effect_scope="snapshot")))

    def test_history_redaction_and_fixed_envelopes(self):
        from cyberlab.common.db.repositories.event_read import _project

        row = dict(event_id="e", seq=9, aggregate_type="sandbox", aggregate_id="b",
                   session_id="s", actor_id="u", created_at=NOW)
        orphan = row | dict(event_type="sandbox.orphaned", visibility="admin")
        ready = row | dict(event_type="sandbox.ready", visibility="student")
        diagnostic = dict(sandbox_id="b", error_code="CLEANUP_FAILED", last_error="private diagnostic")
        endpoint = {"headers": {"authorization": "omit"}}
        data = dict(sandbox_id="b", state="ready", endpoint=endpoint, lease_expires_at=None)
        original = Event(**orphan, payload_json=diagnostic)
        self.assertEqual(_project(original).payload_json["last_error"], "Sandbox cleanup failed")
        self.assertEqual(original.payload_json["last_error"], "private diagnostic")
        original = Event(**ready, payload_json=data)
        view = _project(original)
        self.assertIsNone(view.payload_json["endpoint"])
        self.assertNotIn("omit", view.model_dump_json())
        self.assertEqual(original.payload_json["endpoint"], {"headers": {"authorization": "omit"}})
        for envelope, bad in ((orphan, dict(sandbox_id="b", error_code="CLEANUP_FAILED")),
                              (orphan, dict(diagnostic, last_error=1)), (ready, dict(data, endpoint="invalid")),
                              (orphan, dict(diagnostic, last_error="flag" + "{synthetic}"))):
            with self.assertRaises(ValueError):
                _project(Event(**envelope, payload_json=bad))

    def test_alignment_and_confirmation(self):
        from cyberlab.common.db.repositories.event_read import _project

        row = dict(event_id="e", seq=9, aggregate_id="r", session_id="s", actor_id="u", created_at=NOW)
        sim = row | dict(event_type="sim.stepped", aggregate_type="sim_run", visibility="student")
        alignment = dict(matched_steps=1, deviated_steps=0, detour_steps=0, coverage_ratio=0.5, verdict="partial")
        data = dict(sim_run_id="r", step_no=1, action_id="a", alignment=dict(alignment, extra={"authorization": "omit"}))
        view = _project(Event(**sim, payload_json=data))
        self.assertEqual(view.payload_json["alignment"], alignment)
        self.assertNotIn("omit", view.model_dump_json())
        for change in (dict(matched_steps=True), dict(deviated_steps=-1), dict(detour_steps=1.5),
                       dict(coverage_ratio=1.1), dict(coverage_ratio=-0.1), dict(verdict="unknown")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                _project(Event(**sim, payload_json=dict(data, alignment=alignment | change)))
        report = row | dict(event_type="report.student_confirmed", aggregate_type="report", visibility="teacher",
                            payload_json=dict(report_id="r", version=1))
        self.assertEqual(_project(Event(**report)).payload_json, report["payload_json"])
        for change in (dict(visibility="student"), dict(visibility="admin"), dict(actor_id=None),
                       dict(payload_json=dict(report_id="r", version=True)), dict(payload_json=dict(report_id="r", version=2))):
            with self.subTest(change=change), self.assertRaises(ValueError):
                _project(Event(**(report | change)))

    def test_alignment_ratio_preserves_decimal_precision(self):
        from decimal import Decimal
        from cyberlab.common.db.repositories.event_read import _project_record

        row = dict(event_id="e", seq=9, aggregate_id="r", session_id="s", actor_id="u", created_at=NOW,
                   event_type="sim.stepped", aggregate_type="sim_run", visibility="student")
        template = ('{"sim_run_id":"r","step_no":1,"action_id":"a","alignment":{"matched_steps":1,'
                    '"deviated_steps":0,"detour_steps":0,"verdict":"partial","coverage_ratio":%s}}')
        for raw in ("1.0000000000000001", "-1e-400", "true"):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                _project_record(row | dict(payload_json=template % raw))
        raw = "0.99999999999999999"
        view = _project_record(row | dict(payload_json=template % raw))
        self.assertEqual(view.payload_json["alignment"]["coverage_ratio"], Decimal(raw))
