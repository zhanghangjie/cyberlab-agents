"""§§3.3.12–13, 3.3.16, 3.4–5: report response shape, independent of list visibility."""
import unittest

from pydantic import ValidationError

from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.reports import ReportSection, ReportView
from cyberlab.main_api import create_app

STATUSES = {"draft", "student_confirmed", "teacher_reviewed", "archived"}
SECTION = {"heading": "Summary", "source_refs": ["ref"]}
REPORT = {
    "report_id": "r", "session_id": "s", "evaluation_id": "e", "student_id": "u",
    "version": 1, "report_status": "student_confirmed", "markdown_text": "Summary",
    "sections": [SECTION], "student_notes": None, "teacher_comment": None,
    "missing_evidence": ["ref"], "degraded": False, "archived_at": None,
    "created_at": "2026-01-02T03:04:05Z",
}
PAGE = {"items": [REPORT], "next_cursor": None}


class ReportResponseContractTests(unittest.TestCase):
    def test_shared_response_schema(self):
        spec = create_app().openapi()
        schemas = spec["components"]["schemas"]

        def response_ref(method, path):
            operation = spec["paths"]["/api/v1" + path][method]
            return operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]

        ref = "#/components/schemas/ReportView"
        self.assertEqual(response_ref("get", "/sessions/{session_id}/report"), ref)
        self.assertEqual(response_ref("post", "/reports/{report_id}/confirm"), ref)
        page_ref = response_ref("get", "/reports")
        self.assertRegex(page_ref, r"\A#/components/schemas/[A-Za-z0-9._-]+\Z")
        page = schemas[page_ref.removeprefix("#/components/schemas/")]
        report, section = schemas["ReportView"], schemas["ReportSection"]
        for schema, sample in ((page, PAGE), (report, REPORT), (section, SECTION)):
            self.assertIs(schema["additionalProperties"], False)
            self.assertEqual(set(schema["required"]), set(sample))
            self.assertEqual(set(schema["properties"]), set(sample))
            for key, field in schema["properties"].items():
                if sample[key] is None:
                    self.assertEqual({item["type"] for item in field["anyOf"]}, {"string", "null"})
                else:
                    kind = {str: "string", int: "integer", bool: "boolean", list: "array"}
                    self.assertEqual(field["type"], kind[type(sample[key])])
        fields = report["properties"]
        self.assertEqual(fields["created_at"]["format"], "date-time")
        self.assertIn({"type": "string", "format": "date-time"}, fields["archived_at"]["anyOf"])
        self.assertEqual(set(fields["report_status"]["enum"]), STATUSES)
        self.assertEqual(page["properties"]["items"]["items"]["$ref"], ref)
        self.assertEqual(fields["sections"]["items"]["$ref"], "#/components/schemas/ReportSection")
        self.assertEqual(section["properties"]["source_refs"]["items"]["type"], "string")
        self.assertEqual(fields["missing_evidence"]["items"]["type"], "string")

    def test_nullable_values_and_statuses(self):
        for status in STATUSES:
            view = ReportView.model_validate(REPORT | {"report_status": status})
            self.assertEqual(view.report_status, status)
        populated = REPORT | {"student_notes": "note", "teacher_comment": "ok", "archived_at": REPORT["created_at"]}
        for sample in (PAGE, {"items": [populated], "next_cursor": "cursor"}):
            self.assertEqual(Page[ReportView].model_validate(sample).model_dump(mode="json"), sample)
        with self.assertRaises(ValidationError):
            ReportView.model_validate(REPORT | {"report_status": "confirmed"})

    def test_missing_extra_and_illegal_null_at_each_level(self):
        for model, sample in ((Page[ReportView], PAGE), (ReportView, REPORT), (ReportSection, SECTION)):
            model.model_validate(sample)
            with self.subTest(model=model), self.assertRaises(ValidationError):
                model.model_validate(sample | {"unexpected": 1})
            for key, value in sample.items():
                incomplete = sample.copy()
                del incomplete[key]
                with self.subTest(model=model, missing=key), self.assertRaises(ValidationError):
                    model.model_validate(incomplete)
                if value is not None:
                    with self.subTest(model=model, null=key), self.assertRaises(ValidationError):
                        model.model_validate(sample | {key: None})

    def test_nested_section_validation(self):
        for invalid in ({"heading": "Summary"}, SECTION | {"unexpected": 1}, SECTION | {"source_refs": [None]}):
            page = {"items": [REPORT | {"sections": [invalid]}], "next_cursor": None}
            with self.subTest(section=invalid), self.assertRaises(ValidationError):
                Page[ReportView].model_validate(page)
