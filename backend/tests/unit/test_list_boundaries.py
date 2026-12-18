"""List-only temporal boundaries, phase2 sections 3.3.1, 3.3.7 and 3.3.15-16."""
import unittest
from base64 import urlsafe_b64encode
from datetime import datetime, timezone
from types import SimpleNamespace

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.sessions import _instant, _list_instant
from cyberlab.api.v1.evaluations import _evaluation_boundary, class_evaluations
from cyberlab.api.v1.reports import _report_boundary, confirmed_reports
from cyberlab.api.v1.sessions import _session_boundary, list_sessions


def encoded(raw):
    return urlsafe_b64encode(raw.encode()).decode()


class ListBoundaries(unittest.IsolatedAsyncioTestCase):
    def test_lowest_unit_applies_to_filters_and_all_cursors(self):
        for raw, expected in (
            ("2026-01-02T10.5Z", "2026-01-02T10:30:00Z"),
            ("20260102T1030,5Z", "2026-01-02T10:30:30Z"),
            ("2026-01-02T00,25+01:00", "2026-01-01T23:15:00Z"),
            ("2026-01-02T23:59.75-0130", "2026-01-03T01:29:45Z"),
            ("2026-01-02T10:30:59.1234567Z", "2026-01-02T10:30:59.123456Z"),
            ("2026-01-02T10.0000000003Z", "2026-01-02T10:00:00.000001Z"),
            ("2026-01-02T10:30." + "9" * 5000 + "Z", "2026-01-02T10:30:59.999999Z"),
            ("0001-01-01T00.5+00:30", "0001-01-01T00:00:00Z"),
        ):
            instant = datetime.fromisoformat(expected)
            with self.subTest(expected=expected):
                self.assertEqual(_list_instant(raw), instant)
                self.assertIs(_list_instant(raw).tzinfo, timezone.utc)
                cursor = encoded(f":{raw}|x")
                for parse in (_session_boundary, _evaluation_boundary, _report_boundary):
                    self.assertEqual(parse(cursor), (instant, "x"))

    def test_log_parser_unchanged(self):
        # Existing submissions keep their historical interpretation.
        self.assertEqual(_instant("2026-01-02T10.5Z"), datetime.fromisoformat("2026-01-02T10:00:00.5Z"))

    async def test_bad_inputs_are_rejected_before_list_queries(self):
        timestamp = "2026-01-02T10:30Z"
        key = f":{timestamp}|xxx"
        # Nonzero padding bits decode to the same bytes but do not round-trip.
        canonical = encoded(key)
        self.assertTrue(canonical.endswith("=="))
        alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
        alias = canonical[:-3] + alphabet[alphabet.index(canonical[-3]) + 1] + "=="
        bad = [
            {"from_time": "2026-01-02T10.5Z", "to": "2026-01-02T10:29:59Z"},
            {"from_time": "2026-01-02T10:30,5Z", "to": "2026-01-02T10:30:29Z"},
            {"from_time": "0001-01-01T00.5+01:00"},
            {"to": "9999-12-31T23.75-01:00"},
            {"to": "2026-01-02T10:30.5"},
            {"from_time": "2026-01-02T10.5+01:70"},
        ]
        for cursor in ("", "!", alias, encoded(key + "|y"), encoded(key + "\0"),
                       encoded(f":{timestamp}|"), encoded(key[1:]), encoded(":bad-time|x"),
                       encoded(":0001-01-01T00.5+01:00|x")):
            bad.append({"cursor": cursor})
        for route, args in ((list_sessions, ()), (class_evaluations, ("class",)), (confirmed_reports, ())):
            for query in bad:
                with self.subTest(route=route.__name__, query=query):
                    with self.assertRaises(PlatformError) as raised:
                        await route(*args, user=SimpleNamespace(role="admin"), db=None,
                                    **{"from_time": None, **query})
                    error = raised.exception
                    self.assertEqual((error.status_code, error.code), (400, "VALIDATION_ERROR"))
                    self.assertEqual(error.message, "Invalid request parameters")
                    self.assertIn(error.details, ({}, {"field": "cursor"}))
