"""Phase2 §§3.2–3.3, 5.18. Error envelopes for session, log and history GETs."""
import unittest

from cyberlab.main_api import create_app


class HistoryErrorContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = create_app().openapi()

    def test_route_specific_errors(self):
        paths = self.spec["paths"]
        matrix = {
            "/sessions": {400, 401, 403},
            "/sessions/{session_id}/log-analysis/submissions": {401, 403, 404, 422, 503},
            "/sessions/{session_id}/log-analysis/dataset": {400, 401, 403, 404, 422, 503},
            "/sessions/{session_id}": {401, 403, 404},
            "/sessions/{session_id}/evaluation": {401, 403, 404, 500},
            "/evaluations/{evaluation_id}": {401, 403, 404, 500},
            "/classes/{class_id}/evaluations": {400, 401, 403, 404, 500},
            "/sessions/{session_id}/report": {401, 403, 404, 500},
            "/reports": {400, 401, 403, 500},
        }
        for path, statuses in matrix.items():
            with self.subTest(path=path):
                responses = paths["/api/v1" + path]["get"]["responses"]
                self.assertEqual(set(responses), {"200", "4XX"} | set(map(str, statuses)))
                for status, response in responses.items():
                    schema = response["content"]["application/json"]["schema"]
                    if status != "200":
                        self.assertEqual(schema, {"$ref": "#/components/schemas/ApiError"})
                    else:
                        self.assertNotEqual(schema.get("$ref"), "#/components/schemas/ApiError")

    def test_write_errors(self):
        common = {400, 401, 403, 409, 500}
        matrix = {
            "/sessions": (202, "StartSessionResponse", common | {404, 422, 429, 503}),
            "/sessions/{session_id}/end": (202, "SessionView", common | {422, 503}),
            "/sessions/{session_id}/log-analysis/submissions": (201, "LogAnalysisSubmissionView", common | {422, 503}),
            "/sessions/{session_id}/reports": (202, "ReportTaskResponse", common | {404}),
            "/reports/{report_id}/confirm": (200, "ReportView", common),
            "/evaluations/{evaluation_id}/teacher-review": (200, "EvaluationView", common),
        }
        for path, (success, model, statuses) in matrix.items():
            with self.subTest(path=path):
                responses = self.spec["paths"]["/api/v1" + path]["post"]["responses"]
                self.assertEqual(set(responses), {str(success), "4XX"} | set(map(str, statuses)))
                for status, response in responses.items():
                    schema = response["content"]["application/json"]["schema"]
                    expected = model if status == str(success) else "ApiError"
                    self.assertEqual(schema, {"$ref": "#/components/schemas/" + expected})

    def test_error_envelope(self):
        schemas = self.spec["components"]["schemas"]
        for name, keys in (("ApiError", {"error"}),
                           ("ApiErrorBody", {"code", "message", "details", "request_id"})):
            with self.subTest(name=name):
                schema = schemas[name]
                self.assertEqual(set(schema["properties"]), keys)
                self.assertEqual(set(schema["required"]), keys)
                self.assertIs(schema["additionalProperties"], False)
        self.assertEqual(schemas["ApiError"]["properties"]["error"]["$ref"],
                         "#/components/schemas/ApiErrorBody")
