"""Phase2 §§3.2, 3.3.6, 8–9, 11, 13. Invalid JSON must stop before database access."""
import json
import unittest
from unittest.mock import patch

import httpx
from starlette.exceptions import HTTPException
from starlette.requests import Request

from cyberlab.api import deps
from cyberlab.api.middleware import errors
from cyberlab.main_api import create_app

ROOT = "/api/v1/sessions"
PATHS = (ROOT, ROOT + "/s/log-analysis/submissions", ROOT + "/s/end", ROOT + "/s/reports",
         "/api/v1/evaluations/e/teacher-review")
DETAIL = "There was an error parsing the body"
PROBE = "private-input-marker"


class SessionJsonErrorTests(unittest.IsolatedAsyncioTestCase):
    async def test_bad_json_never_obtains_session_or_echoes_input(self):
        transport = httpx.ASGITransport(app=create_app())
        client = await self.enterAsyncContext(httpx.AsyncClient(transport=transport, base_url="http://test"))
        factory = self.enterContext(patch.object(deps, "_session_factory", side_effect=AssertionError))
        logger = self.enterContext(patch.object(errors, "logger"))
        headers = {"Content-Type": "application/json", "Idempotency-Key": "header-" + PROBE}
        for path in PATHS:
            for case, suffix in (("encoding", b"\xff"), ("syntax", b"}")):
                with self.subTest(path=path, case=case):
                    content = b'{"' + PROBE.encode() + b'":' + suffix
                    reply = await client.post(path, headers=headers, content=content)
                    factory.assert_not_called()
                    self.assertNotIn(PROBE, reply.text)
                    self.assertNotIn(PROBE, str(logger.mock_calls))
                    self.assertEqual(reply.status_code, 400)
                    request_id = reply.headers["X-Request-ID"]
                    self.assertRegex(request_id, r"^[a-f0-9]{32}$")
                    self.assertEqual(reply.json(), {"error": {
                        "code": "VALIDATION_ERROR", "message": "Invalid request parameters",
                        "details": {}, "request_id": request_id,
                    }})

    async def test_only_exact_post_parser_errors_are_reclassified(self):
        route = ROOT + "/s/reports"
        self.enterContext(patch.object(errors, "logger"))
        for method, path, status, detail, cause in (
            ("GET", route, 400, DETAIL, ValueError()),
            ("POST", "/api/v1/reports/r/confirm", 400, DETAIL, ValueError()),
            ("POST", route + "/more", 400, DETAIL, ValueError()),
            ("POST", ROOT + "/s/extra/reports", 400, DETAIL, ValueError()),
            ("POST", route, 400, PROBE, ValueError()),
            ("POST", route, 400, DETAIL, None),
            ("POST", route, 400, DETAIL, RuntimeError(PROBE)),
            ("POST", route, 418, DETAIL, ValueError()),
        ):
            with self.subTest(method=method, path=path, status=status, cause=type(cause).__name__):
                request = Request({"type": "http", "method": method, "path": path})
                exc = HTTPException(status, detail)
                exc.__cause__ = cause
                reply = await errors.http_exception_handler(request, exc)
                self.assertEqual(reply.status_code, 500)
                self.assertEqual(json.loads(reply.body)["error"]["code"], "INTERNAL_ERROR")
                self.assertNotIn(PROBE.encode(), reply.body)
