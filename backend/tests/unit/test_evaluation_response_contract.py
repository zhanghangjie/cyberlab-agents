"""US-013 §3.5: one success contract for evaluation details, initial review and lists."""
import json
import unittest

from cyberlab.api.v1.evaluations import class_evaluations, evaluation_detail, session_evaluation
from cyberlab.main_api import create_app
from test_evaluation_page_consistency import USER, Results, Row, detail_results, sample

FIELDS = set("evaluation_id session_id student_id evaluator_teacher_id scores process_penalty "
             "weighted_total weights_snapshot comment_text evidence_refs missing_evidence status "
             "version created_at confirmed_at degraded".split())
SCORES = {"practical", "innovation", "teamwork", "literacy"}
NULLABLE = {"evaluator_teacher_id": "string", "confirmed_at": "string", "weighted_total": "number"}


class EvaluationResponseTests(unittest.IsolatedAsyncioTestCase):
    def test_shared_success_schema(self):
        spec = create_app().openapi()
        schemas = spec["components"]["schemas"]

        def response(path, method="get"):
            operation = spec["paths"]["/api/v1" + path][method]
            return operation["responses"]["200"]["content"]["application/json"]["schema"]["$ref"]

        ref = "#/components/schemas/EvaluationView"
        self.assertEqual(response("/sessions/{session_id}/evaluation"), ref)
        self.assertEqual(response("/evaluations/{evaluation_id}"), ref)
        self.assertEqual(response("/evaluations/{evaluation_id}/teacher-review", "post"), ref)
        page = schemas[response("/classes/{class_id}/evaluations").split("/")[-1]]
        self.assertEqual(page["properties"]["items"]["items"]["$ref"], ref)
        for name, keys, nullable in (("EvaluationView", FIELDS, NULLABLE),
                                     ("ScoreSet", SCORES, dict.fromkeys(SCORES, "number"))):
            schema = schemas[name]
            self.assertIs(schema["additionalProperties"], False)
            self.assertEqual(set(schema["required"]), keys)
            self.assertEqual(set(schema["properties"]), keys)
            for key, item in schema["properties"].items():
                if key in nullable:
                    self.assertEqual({v["type"] for v in item["anyOf"]}, {"null", nullable[key]})
                else:
                    self.assertNotIn("anyOf", item)
        fields = schemas["EvaluationView"]["properties"]
        self.assertEqual(fields["scores"]["$ref"], "#/components/schemas/ScoreSet")
        self.assertEqual(fields["weights_snapshot"]["$ref"], "#/components/schemas/WeightSet")

    async def test_serialized_page_matches_both_details(self):
        a, b = sample("3"), sample("2", True)
        db = Results([Row(class_id="c")], ["e3", "e2"], [a.row, b.row],
                     [b.report], [b.revision], [b.task], [b.event])
        page = await class_evaluations("c", USER, db, from_time=None)
        data = json.loads(page.model_dump_json())
        self.assertEqual(set(data), {"items", "next_cursor"})
        self.assertIsNone(data["next_cursor"])
        for item, entry in zip(data["items"], (a, b), strict=True):
            self.assertEqual(set(item), FIELDS)
            self.assertEqual(set(item["scores"]), SCORES)
            self.assertEqual(set(item["weights_snapshot"]), SCORES)
            for read, key in ((session_evaluation, entry.row.session_id),
                              (evaluation_detail, entry.row.evaluation_id)):
                db = detail_results(entry) if entry.revision else Results([entry.row])
                detail = await read(key, USER, db)
                self.assertEqual(item, json.loads(detail.model_dump_json()))
            for key in NULLABLE:
                self.assertEqual(item[key] is None, entry is a)
        self.assertEqual(data["items"][0]["scores"], dict(dict.fromkeys(SCORES), practical=0))
        self.assertEqual(data["items"][1]["scores"], dict(dict.fromkeys(SCORES, 0), practical=25))
