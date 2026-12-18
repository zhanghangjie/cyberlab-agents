"""§3.3.12: a draft must not produce a second confirmation. SQL is recorded, not executed."""
import secrets
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import BackgroundTasks, Request

from cyberlab.api.deps import to_user_view
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.reports import confirm_report
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import JWT_KEY_ENV, create_access_token
from test_evaluation_page_consistency import NOW, sample


class RecordingSession:
    def __init__(self):
        self.is_active = True
        self.data = sample("1")
        self.data.report.status = "draft"
        self.data.row.__dict__.update(class_id="c", assignment_id="a", scenario_id="logs", class_status="active")
        self.user = SimpleNamespace(user_id="u", role="student", status="active", username="u", student_no=None,
                                    email=None, display_name="U", auth_provider="local", must_change_password=False,
                                    created_at=NOW, last_login_at=None, password_hash=secrets.token_hex(16))
        self.history, self.calls = [], []

    def in_transaction(self):
        return True

    def expire_all(self):
        self.calls.append("expire")

    async def get(self, model, key):
        self.calls.append("account" if model is User else "task")
        return self.user if model is User else self.data.task

    async def scalar(self, statement):
        sql = " ".join(str(statement).split())
        if "nextval" in sql:
            self.calls.append("sequence")
            return 5
        return self.data.row.session_id if "reports.session_id FROM" in sql else self.data.report.report_id

    async def scalars(self, statement):
        return SimpleNamespace(all=lambda: [self.data.report])

    async def execute(self, statement, params=None):
        sql = " ".join(str(statement).split())
        if "FROM events" in sql:
            self.calls.append((sql, params))
            return SimpleNamespace(all=lambda: self.history)
        if sql.startswith("INSERT INTO events"):
            self.calls.append(params["event_type"])
        return SimpleNamespace(one_or_none=lambda: self.data.row)

    async def flush(self):
        self.calls.append("flush")


class ConfirmationGuardTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict("os.environ", {JWT_KEY_ENV: secrets.token_hex(32)}))
        self.db, self.tasks = RecordingSession(), BackgroundTasks()
        self.report = self.db.data.report
        token = create_access_token("u", "student", 300, self.db.user.password_hash)
        path = "/api/v1/reports/" + self.report.report_id + "/confirm"
        headers = [(b"authorization", ("Bearer " + token).encode()),
                   (b"idempotency-key", ("report-confirm:" + self.report.report_id).encode())]

        async def receive():
            return dict(type="http.request", body=b"", more_body=False)

        self.request = lambda: Request(dict(type="http", method="POST", path=path, headers=headers), receive)

    async def confirm(self):
        return await confirm_report(self.report.report_id, self.request(), to_user_view(self.db.user), self.db, self.tasks)

    async def test_existing_evidence_prevents_mutation(self):
        self.db.history.append(self.db.data.event)
        with self.assertRaises(PlatformError) as raised:
            await self.confirm()
        error = raised.exception
        self.assertEqual((error.status_code, error.code, error.message), (500, "INTERNAL_ERROR", "Internal server error"))
        self.assertEqual((self.report.status, self.tasks.tasks, error.details), ("draft", [], {}))
        self.assertEqual(self.db.calls[:3], ["expire", "account", "task"])
        (sql, params), = self.db.calls[3:]
        self.assertIn("event_type='report.student_confirmed'", sql)
        self.assertIn("(aggregate_id=:rid OR payload_json->>'report_id'=:rid)", sql)
        self.assertEqual(params, {"rid": self.report.report_id})

    async def test_accepted_once_then_locked(self):
        self.assertEqual((await self.confirm()).report_status, "student_confirmed")
        self.assertEqual(self.db.calls[-3:], ["flush", "sequence", "report.student_confirmed"])
        self.db.calls.clear()
        with self.assertRaises(PlatformError) as raised:
            await self.confirm()
        self.assertEqual((raised.exception.status_code, raised.exception.code), (409, "REPORT_LOCKED"))
        self.assertEqual(self.db.calls, ["expire", "account"])
        self.assertEqual(len(self.tasks.tasks), 1)
