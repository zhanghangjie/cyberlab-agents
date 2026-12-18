"""§3.3.15 offline checks of real SQL and evidence validation, no database doubles."""
import unittest
from collections import namedtuple
from types import SimpleNamespace

from sqlalchemy.dialects import postgresql

from cyberlab.common.db.repositories.evaluation_batch import _event_query, _index, _revision_query
from cyberlab.common.db.repositories.evaluation_review import check_confirmation_events
from cyberlab.common.db.repositories.reports import ReportDenied, check_report_links


class BatchTests(unittest.TestCase):
    def test_exact_key_sets(self):
        a, b, c = (SimpleNamespace(key=k) for k in "abc")
        self.assertEqual(_index([b, a], "key", ["a", "b"]), {"a": a, "b": b})
        for rows in ([a], [a, b, c], [b, b], [a, c]):
            with self.assertRaises(ValueError):
                _index(rows, "key", ["a", "b"])
        with self.assertRaises(ValueError):
            _index([a, b], "key", ["a", "a"])

    def test_links_and_conflicting_confirmation_keys(self):
        report = SimpleNamespace(student_id="s", evaluation_id="e", session_id="a", report_id="r")
        row = SimpleNamespace(student_id="s", evaluation_id="other", version=2)
        with self.assertRaises(ReportDenied):
            check_report_links(SimpleNamespace(role="teacher"), row, [report])
        event = namedtuple("Event", "kind aggregate_id session actor visibility payload_json")
        valid = event("report", "r", "a", "s", "teacher", {"report_id": "r", "version": 1})
        check_confirmation_events(report, [valid])
        for wrong in (valid._replace(aggregate_id="other"), valid._replace(actor="other"),
                      valid._replace(payload_json={"report_id": "other", "version": 1}),
                      valid._replace(payload_json={"report_id": "r", "version": True})):
            with self.assertRaises(ValueError):
                check_confirmation_events(report, [wrong])

    def test_postgresql_queries_preserve_ambiguous_evidence(self):
        def sql(query):
            compiled = query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})
            return " ".join(str(compiled).split())
        events = sql(_event_query(["a", "b"]))
        self.assertIn("events.event_type = 'report.student_confirmed'", events)
        self.assertIn("events.aggregate_id IN ('a', 'b') OR", events)
        self.assertIn("events.payload_json ->> 'report_id'", events)
        self.assertNotIn("DISTINCT", events)
        self.assertTrue(events.endswith("LIMIT 3"))
        revisions = sql(_revision_query(["a", "b"]))
        for name in ("old_scores_json", "new_scores_json"):
            self.assertIn(f"CAST(evaluation_revisions.{name} AS TEXT)", revisions)
        self.assertTrue(revisions.endswith("WHERE evaluation_revisions.evaluation_id IN ('a', 'b') LIMIT 3"))
