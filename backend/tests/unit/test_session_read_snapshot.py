"""US-009/010/012/013/014 §§3.3.7,8,10,12,14,15,16: actual ASGI dependencies and SQL order, without database connections."""
import secrets
import unittest
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from cyberlab.api import deps
from cyberlab.db.models.users import User
from cyberlab.domain.auth.jwt import JWT_KEY_ENV, create_access_token
from cyberlab.main_api import create_app

ROOT = "/api/v1/sessions"
DATA = ROOT + "/s/log-analysis/dataset"
LATEST = ROOT + "/s/log-analysis/submissions"
CLASS_LIST = "/api/v1/classes/c/evaluations"
REPORT_LIST = "/api/v1/reports"
READS = (DATA, LATEST, ROOT + "/s/evaluation", "/api/v1/evaluations/e",
         ROOT + "/s/report", CLASS_LIST, REPORT_LIST, ROOT, ROOT + "/s")
START = "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY"


class RecordingSession:
    def __init__(self, user):
        self.user = user
        self.calls = []

    async def get(self, model, key):
        self.calls.append((model, key))
        return self.user

    def history_row(self, statement):
        if "users LEFT OUTER JOIN sessions" not in str(statement):
            raise AssertionError("Unexpected history query")
        return dict(session_id="s", student_id="u", class_id="c", assignment_id="a", scenario_id="logs",
                    scenario_version=1, attempt_no=1, status="active", end_reason=None, started_at=None,
                    ended_at=None, last_heartbeat_at=None, created_at=datetime.now(UTC), score_summary=None)

    async def scalars(self, statement):
        self.calls.append("list")
        row = self.history_row(statement)
        return SimpleNamespace(all=lambda: [row])

    async def execute(self, statement):
        if str(statement) == START:
            self.calls.append(START)
            return
        if "users LEFT OUTER JOIN sessions" in str(statement):
            self.calls.append("detail")
            row = self.history_row(statement)
            return SimpleNamespace(mappings=lambda: SimpleNamespace(one_or_none=lambda: row))
        self.calls.append("read")
        if "sim_runs" not in str(statement):
            raise AssertionError("Unexpected query")
        sub = dict(submission_id="sub_" + "0" * 26, version=1, client_seq=1,
                   items=dict(suspicious_sources=[], timeline=[], remediation=[], notes=None))
        state = dict(dataset_id="ds_demo", randomization_seed="seed", submission=sub,
                     submitted_at="2026-01-01T00:00:00Z")
        run = SimpleNamespace(status="submitted", seed="seed", scenario_id="logs", session_id="s",
                              sim_run_id="r", state_json=state)
        return SimpleNamespace(all=lambda: [("logs", 1, "log_analysis", run)])

    async def commit(self):
        self.calls.append("commit")

    async def rollback(self):
        self.calls.append("rollback")


class LogSnapshotTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.enterContext(patch.dict("os.environ", {JWT_KEY_ENV: secrets.token_hex(32)}))
        self.user = SimpleNamespace(user_id="u", role="student", status="active", username="u",
                                    student_no=None, display_name="U", email=None, auth_provider="local",
                                    must_change_password=False, created_at=datetime.now(UTC), last_login_at=None,
                                    password_hash=secrets.token_hex(16))
        self.token = create_access_token("u", "admin", 300, self.user.password_hash)
        self.sessions = []

        @asynccontextmanager
        async def factory():
            session = RecordingSession(self.user)
            self.sessions.append(session)
            yield session

        self.enterContext(patch.object(deps, "_session_factory", factory))
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=create_app()), base_url="http://test"))

    async def check(self, path, token, expected, calls, *, method="GET"):
        self.sessions.clear()
        headers = {"Authorization": "Bearer " + token} if token else {}
        reply = await self.client.request(method, path, headers=headers)
        self.assertEqual(reply.status_code, expected[0])
        if expected[0] != 200:
            self.assertEqual(reply.json()["error"]["code"], expected[1])
        self.assertEqual(len(self.sessions), 1)
        self.assertEqual(self.sessions[0].calls, calls)
        return reply

    async def test_snapshot_before_user_lookup_for_each_read(self):
        calls = [START, (User, "u"), "read", "commit"]
        first = await self.check(DATA + "?limit=1", self.token, (200,), calls)
        cursor = first.json()["next_cursor"]
        self.assertTrue(cursor)
        await self.check(DATA + "?cursor=" + cursor, self.token, (200,), calls)
        await self.check(LATEST, self.token, (200,), calls)

    async def test_session_history_reauthenticates_each_request(self):
        for path, operation in ((ROOT, "list"), (ROOT + "/s", "detail")):
            with self.subTest(path=path):
                await self.check(path, self.token, (200,), [START, (User, "u"), operation, "commit"])
                with patch.dict(vars(self.user), password_hash=secrets.token_hex(16)):
                    await self.check(path, self.token, (401, "UNAUTHENTICATED"), [START, (User, "u"), "rollback"])

    async def test_invalid_credentials_do_not_start_sql(self):
        expired = create_access_token("u", "student", -60, self.user.password_hash)
        for path in READS:
            for case, token, code in (("missing", None, "UNAUTHENTICATED"),
                                      ("invalid", "invalid", "UNAUTHENTICATED"),
                                      ("expired", expired, "TOKEN_EXPIRED")):
                with self.subTest(path=path, case=case):
                    await self.check(path, token, (401, code), ["rollback"])

    async def test_rejected_identity_never_reads_log(self):
        for changes, expected in ((dict(status="disabled"), (403, "USER_DISABLED")),
                                  (dict(must_change_password=True), (403, "PASSWORD_CHANGE_REQUIRED")),
                                  (dict(password_hash=secrets.token_hex(16)), (401, "UNAUTHENTICATED"))):
            with patch.dict(vars(self.user), changes):
                for path in READS:
                    await self.check(path, self.token, expected, [START, (User, "u"), "rollback"])

        self.user = None
        for path in READS:
            await self.check(path, self.token, (401, "UNAUTHENTICATED"), [START, (User, "u"), "rollback"])

    async def test_student_cannot_list_even_with_admin_claim(self):
        for path in (CLASS_LIST, REPORT_LIST):
            with self.subTest(path=path):
                await self.check(path, self.token, (403, "FORBIDDEN"), [START, (User, "u"), "rollback"])

    async def test_history_writes_do_not_inherit_read_only_snapshot(self):
        self.user.status = "disabled"
        for path in (ROOT + "/s/reports", "/api/v1/reports/r/confirm", "/api/v1/evaluations/e/teacher-review"):
            with self.subTest(path=path):
                await self.check(path, self.token, (403, "USER_DISABLED"), [(User, "u"), "rollback"], method="POST")

    async def test_other_session_operations_keep_normal_authentication(self):
        self.user.status = "disabled"
        for method, path in (("POST", LATEST), ("POST", ROOT), ("POST", ROOT + "/s/end")):
            await self.check(path, self.token, (403, "USER_DISABLED"), [(User, "u"), "rollback"], method=method)
