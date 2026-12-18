"""§3.3.6 and §§3.3.11–13: optional raw headers documented without automatic parsing."""
import unittest

from cyberlab.api.v1 import evaluations, reports, sessions
from cyberlab.main_api import create_app


CASES = (
    (sessions.router, "/sessions", "client_request_id", "202", "StartSessionResponse"),
    (reports.router, "/sessions/{session_id}/reports", "log-report:{session_id}", "202", "ReportTaskResponse"),
    (reports.router, "/reports/{report_id}/confirm", "report-confirm:{report_id}", "200", "ReportView"),
    (evaluations.review_router, "/evaluations/{evaluation_id}/teacher-review",
     "initial-review:{evaluation_id}", "200", "EvaluationView"),
)


def keys(operation):
    return [p for p in operation.get("parameters", []) if p.get("name", "").lower() == "idempotency-key"]


class IdempotencyContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.paths = create_app().openapi()["paths"]

    def test_optional_unique_key_and_operation_specific_rules(self):
        for _, path, value, status, model in CASES:
            with self.subTest(path=path):
                operation = self.paths["/api/v1" + path]["post"]
                parameters = keys(operation)
                self.assertEqual(len(parameters), 1)
                param = parameters[0]
                self.assertEqual(param["in"], "header")
                self.assertEqual(param["name"], "Idempotency-Key")
                self.assertIs(param["required"], False)
                for obj in (param, param["schema"]):
                    self.assertTrue({"default", "example", "examples"}.isdisjoint(obj))
                schema = param["schema"]
                self.assertEqual(schema["type"], "string")
                description = param["description"]
                for text in (value, "exactly once", "Empty", "duplicate", "mismatched", "400"):
                    self.assertIn(text, description)
                if path == "/sessions":
                    self.assertEqual((schema["minLength"], schema["maxLength"]), (8, 64))
                    self.assertIn("UTF-8", description)
                    self.assertIn("without trimming or normalization", description)
                else:
                    self.assertEqual(schema["minLength"], 1)
                    self.assertIn("byte for byte", description)
                if path.endswith("/teacher-review"):
                    self.assertIn("do not return a cached success", description)
                if path.endswith("/confirm"):
                    self.assertNotIn("requestBody", operation)
                response = operation["responses"][status]["content"]["application/json"]
                self.assertEqual(response["schema"]["$ref"], "#/components/schemas/" + model)

    def test_no_automatic_key_parsing(self):
        # Inspect the registered source routers, as application includes can be lazy.
        for router, path, *_ in CASES:
            with self.subTest(path=path):
                routes = [r for r in router.routes if r.path == path and "POST" in r.methods]
                self.assertEqual(len(routes), 1)
                pending = [routes[0].dependant]
                while pending:
                    node = pending.pop()
                    self.assertNotIn("idempotency-key", [field.alias.lower() for field in node.header_params])
                    pending.extend(node.dependencies)

    def test_related_reads_have_no_key(self):
        for path in ("/sessions", "/sessions/{session_id}", "/sessions/{session_id}/report",
                     "/reports", "/sessions/{session_id}/evaluation", "/evaluations/{evaluation_id}",
                     "/classes/{class_id}/evaluations"):
            with self.subTest(path=path):
                self.assertEqual(keys(self.paths["/api/v1" + path]["get"]), [])
