"""US-011 §3.3.6: assignment timestamps are instants, including fractional hours and minutes."""
import unittest
from datetime import UTC, datetime

from pydantic import ValidationError

from cyberlab.api.schemas.assignments import AssignmentCreateRequest, AssignmentPatchRequest


class AssignmentInstantsTests(unittest.TestCase):
    def cases(self, values):
        for model, extra in ((AssignmentCreateRequest, {"scenario_id": "logs"}), (AssignmentPatchRequest, {})):
            for field in ("start_at", "due_at", "grading_deadline"):
                for value in values:
                    yield model, field, {field: value, **extra}

    def test_instants_in_utc(self):
        values = {
            "2099-01-01T00.5+01:00": datetime(2098, 12, 31, 23, 30, tzinfo=UTC),
            "2099-01-01T12:30,5+01:00": datetime(2099, 1, 1, 11, 30, 30, tzinfo=UTC),
            "20990101T123045Z": datetime(2099, 1, 1, 12, 30, 45, tzinfo=UTC),
            "20990101T2359.5-0130": datetime(2099, 1, 2, 1, 29, 30, tzinfo=UTC),
            "2099-01-01T12:30:45.1234569+0000": datetime(2099, 1, 1, 12, 30, 45, 123456, UTC),
            "2099-01-01T12." + "9" * 5000 + "Z": datetime(2099, 1, 1, 12, 59, 59, 999999, UTC),
            None: None,
        }
        for model, field, data in self.cases(values):
            with self.subTest(model=model.__name__, field=field, value=str(data[field])[:32]):
                result = getattr(model.model_validate(data), field)
                self.assertEqual(result, values[data[field]])
                if result is not None:
                    self.assertIs(result.tzinfo, UTC)

    def test_invalid_instants_rejected(self):
        values = (1, False, {}, "2099-01-01T12:00", "2099-01-01t12:00Z", "20990101 123000Z",
                  "2099-02-29T12:00Z", "2099-01-01T12:00+00:70", "2099-01-01T12:00-0260",
                  "2099-01-01T12:00+24:00", "0001-01-01T00.5+01:00", "99991231T2359.5-0100")
        for model, field, data in self.cases(values):
            with self.subTest(model=model.__name__, field=field, value=data[field]):
                with self.assertRaises(ValidationError):
                    model.model_validate(data)
