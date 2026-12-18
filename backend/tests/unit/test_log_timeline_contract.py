"""US-010 §3.3.8: normalized submissions and read-only historical replay."""
import json
import unittest
from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import BackgroundTasks
from pydantic import ValidationError

from cyberlab.agents.evaluator import score_log
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.sessions import LogAnalysisSubmissionRequest
from cyberlab.api.v1 import sessions
from cyberlab.api.v1.sessions import _is_replay, _log_state, _submission_view
from cyberlab.common.db.repositories.evaluation import read_log_evidence


def payload(when):
    entry = dict(occurred_at=when, source_ip="192.0.2.1", event_type="visit", description="sample")
    return dict(client_seq=3, suspicious_sources=[], timeline=[entry], remediation=[])


def items(when):
    body = LogAnalysisSubmissionRequest.model_validate(payload(when))
    return body.model_dump(mode="json", exclude={"client_seq"})


def stored(when):
    data = payload(when)
    seq = data.pop("client_seq")
    sub = dict(submission_id="sub_" + "0" * 26, client_seq=seq, version=2, items=dict(data, notes=None))
    state = dict(dataset_id="sample", randomization_seed="seed", submission=sub,
                 submitted_at="2026-01-02T12:00:00Z")
    return SimpleNamespace(status="submitted", seed="seed", session_id="s", sim_run_id="r", state_json=state)


class TimelineContractTests(unittest.TestCase):
    def test_new_fractional_units_and_equivalent_offsets(self):
        for clock, canonical in (("10.5Z", "10:30:00Z"), ("1030,5Z", "10:30:30Z"),
                                 ("11:30.5+01:00", "10:30:30Z"), ("10:30:00.5Z", "10:30:00.500000Z"),
                                 ("10.0000000003Z", "10:00:00.000001Z")):
            with self.subTest(clock=clock):
                value = items("2026-01-02T" + clock)
                expected = "2026-01-02T" + canonical
                self.assertEqual(value["timeline"][0]["occurred_at"], expected)
                self.assertIsNone(value["notes"])
                run = stored(expected)
                self.assertTrue(_is_replay(_log_state(run)["submission"], 3, value))

    def test_old_collision_does_not_allow_two_interpretations(self):
        raw = "2026-01-02T10.5Z"
        old = "2026-01-02T10:00:00.500000Z"
        for persisted in (old, raw, "2026-01-02T11:00:00.5+01:00"):
            run = stored(persisted)
            before = deepcopy(run.state_json)
            state = _log_state(run)
            last = state["submission"]
            self.assertTrue(_is_replay(last, 3, items(old)))
            self.conflict(last, 3, items(raw))
            self.assertFalse(_is_replay(last, 5, items(raw)))
            view = _submission_view(run, state).model_dump(mode="json")
            self.assertEqual(view["timeline"][0]["occurred_at"], old)
            self.assertNotIn("client_seq", view)
            self.assertEqual(view["version"], 2)
            self.assertEqual(view["submission_id"], last["submission_id"])
            self.assertEqual(view["submitted_at"], before["submitted_at"])
            self.assertEqual(run.state_json, before)

    def conflict(self, last, seq, value):
        with self.assertRaises(PlatformError) as error:
            _is_replay(last, seq, value)
        self.assertEqual((error.exception.status_code, error.exception.code), (409, "IDEMPOTENCY_CONFLICT"))

    def test_complete_items_and_sequence(self):
        run = stored("2026-01-02T10:30:00Z")
        run.state_json["submission"]["items"]["timeline"].extend(payload("2026-01-02T10:00Z")["timeline"])
        last = _log_state(run)["submission"]
        value = last["items"]
        self.assertFalse(_is_replay(None, 3, value))
        self.assertTrue(_is_replay(last, 3, dict(reversed(list(value.items())))))
        self.conflict(last, 2, value)
        self.conflict(last, 3, dict(value, notes="changed"))
        self.conflict(last, 3, dict(value, timeline=value["timeline"][::-1]))

    def test_client_cannot_select_readback_mode(self):
        for key in ("context", "_STORED_TIMELINE"):
            for nested in (False, True):
                body = payload("2026-01-02T10.5Z")
                target = body["timeline"][0] if nested else body
                target[key] = True
                with self.assertRaises(ValidationError):
                    LogAnalysisSubmissionRequest.model_validate(body)

    def test_invalid_input_and_corrupt_storage(self):
        for bad in (None, 0, "private-marker", "2026-01-02T10.5", "0001-01-01T00:00+01:00"):
            with self.assertRaises(ValidationError):
                items(bad)
            run = stored(bad)
            original = deepcopy(run.state_json)
            with self.assertRaises(PlatformError) as error:
                _log_state(run)
            self.assertEqual((error.exception.status_code, error.exception.code), (503, "SCENARIO_UNAVAILABLE"))
            self.assertEqual(error.exception.details, {})
            self.assertNotIn("private-marker", str(error.exception))
            self.assertEqual(run.state_json, original)


class EvaluationTimelineTests(unittest.IsolatedAsyncioTestCase):
    LOW = "0001-01-01T00:00+01:00"
    HIGH = "9999-12-31T23:59-01:00"

    async def evidence(self, run, truth_at):
        # Synthetic SQL result only. Repository validation and scoring run unchanged.
        truth = dict(event_id="e", occurred_at=truth_at, source_ip="192.0.2.1", event_type="visit")
        hidden = dict(timeline_truth=[truth], suspicious_sources=[])
        config = json.dumps({
            "evaluation.log_weights": {"suspicious_source": 0.5, "timeline": 0.3, "remediation": 0.2},
            "evaluation.log_match": {"timeline_tolerance_seconds": 60},
            "evaluation.min_available_components": 2,
        })
        row = (hidden, "sample", "scene", "scene", run.state_json, run.seed, run.status, config)

        async def execute(statement, params):
            return SimpleNamespace(all=lambda: [row])

        return await read_log_evidence(SimpleNamespace(execute=execute), run.session_id)

    async def test_version_cannot_exceed_client_sequence(self):
        when = "2026-01-02T10:00:00Z"
        for version, seq in ((1, 1), (2, 2), (2, 7)):
            with self.subTest(version=version, seq=seq):
                run = stored(when)
                run.state_json["submission"].update(version=version, client_seq=seq)
                last = _log_state(run)["submission"]
                self.assertTrue(_is_replay(last, seq, items(when)))
                _, answers, _ = await self.evidence(run, when)
                self.assertEqual(answers, last["items"])

        for version, seq in ((2, 1), (4, 3), (True, 1), (1, True), (0, 1), (1, 0)):
            run = stored(when)
            run.state_json["submission"].update(version=version, client_seq=seq)
            before = deepcopy(run.state_json)
            with self.subTest(source="api", version=version, seq=seq):
                with self.assertRaises(PlatformError) as caught:
                    _log_state(run)
                self.assertEqual((caught.exception.status_code, caught.exception.code),
                                 (503, "SCENARIO_UNAVAILABLE"))
                self.assertEqual(caught.exception.details, {})
            with self.subTest(source="worker", version=version, seq=seq):
                with self.assertRaisesRegex(ValueError, "^Invalid log evidence$"):
                    await self.evidence(run, when)
            self.assertEqual(run.state_json, before)

    async def test_sealed_run_rejects_replay_and_new_submission(self):
        # Reproduce an active session returning a sealed run after lock checks.
        when = "2026-01-02T10:00:00Z"
        actor = SimpleNamespace(role="student", user_id="u")
        for seq in (3, 4):
            with self.subTest(seq=seq):
                run = stored(when)
                run.ended_at = datetime(2026, 1, 3, tzinfo=UTC)
                run.state_json["dataset_id"] = "ds_demo"
                before = deepcopy(run)
                body = LogAnalysisSubmissionRequest.model_validate(dict(payload(when), client_seq=seq))
                db = SimpleNamespace(scalar=AsyncMock(return_value=run.ended_at), flush=AsyncMock())
                tasks = BackgroundTasks()
                with patch.object(sessions, "_read_log", return_value=("logs", 1, run)), \
                        patch.object(sessions, "append_event", return_value=1) as append:
                    with self.assertRaises(PlatformError) as caught:
                        await sessions.submit_log("s", body, None, actor, db, tasks)
                self.assertEqual((caught.exception.status_code, caught.exception.code),
                                 (503, "SCENARIO_UNAVAILABLE"))
                self.assertEqual(caught.exception.details, {})
                self.assertEqual(run, before)
                db.scalar.assert_not_called()
                db.flush.assert_not_called()
                append.assert_not_called()
                self.assertEqual(tasks.tasks, [])
                self.assertEqual(_submission_view(run, _log_state(run)).version, 2)

    async def test_historical_submission_time_projection(self):
        for raw, expected in (("2026-W01-5T10Z", "10:00:00Z"), ("2026-01-02T11+01:00", "10:00:00Z"),
                              ("2026-01-02T10.5Z", "10:00:00.500000Z"),
                              ("2026-01-02T11:00:00.123456+01:00", "10:00:00.123456Z")):
            with self.subTest(raw=raw):
                run = stored("2026-01-02T10:00:00Z")
                run.state_json["submitted_at"] = raw
                before = deepcopy(run.state_json)
                result = _submission_view(run, _log_state(run)).model_dump(mode="json")
                self.assertEqual(result["submitted_at"], "2026-01-02T" + expected)
                self.assertEqual(run.state_json, before)

    async def test_historical_and_new_timeline_scoring(self):
        for raw, new, expected, truth_at, matched in (
            ("2026-W01-5T10Z", False, "10:00:00Z", "10:01:00Z", 1),
            ("2026-01-02T11+01:00", False, "10:00:00Z", "10:01:00.000001Z", 0),
            ("2026-01-02T10.5Z", False, "10:00:00.500000Z", "10:01:00.5Z", 1),
            ("2026-01-02T10.5Z", True, "10:30:00Z", "10:31:00Z", 1),
        ):
            with self.subTest(raw=raw, new=new):
                run = stored(raw)
                if new:
                    run.state_json["submission"]["items"] = items(raw)
                run.state_json["submitted_at"] = raw
                before = deepcopy(run.state_json)
                saved = _log_state(run)["submission"]["items"]
                self.assertEqual(saved["timeline"][0]["occurred_at"], "2026-01-02T" + expected)
                hidden, answers, config = await self.evidence(run, "2026-01-02T" + truth_at)
                score = score_log(hidden, answers, config)
                self.assertEqual(score, score_log(hidden, saved, config))
                self.assertEqual(score.components[1].matched, matched)
                self.assertEqual(score.practical_score, 37.5 * matched)
                self.assertEqual(run.state_json, before)

    async def test_corrupt_student_evidence_fails_before_scoring(self):
        for bad in (self.LOW, self.HIGH, "2026-01-02T10:00+01:70", "private-marker"):
            for field in ("submitted_at", "occurred_at"):
                with self.subTest(field=field, bad=bad):
                    run = stored("2026-01-02T10:00Z" if field == "submitted_at" else bad)
                    if field == "submitted_at":
                        run.state_json[field] = bad
                    before = deepcopy(run.state_json)
                    with self.assertRaises(PlatformError) as error:
                        _log_state(run)
                    self.assertEqual(error.exception.status_code, 503)
                    with self.assertRaisesRegex(ValueError, "^Invalid log evidence$"):
                        await self.evidence(run, "2026-01-02T10:00:00Z")
                    self.assertEqual(run.state_json, before)

    async def test_hidden_truth_keeps_separate_format_and_utc_bounds(self):
        for bad in (self.LOW, self.HIGH, "2026-W01-5T10:00Z", "2026-01-02T10Z"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "^Invalid log evidence$"):
                await self.evidence(stored("2026-01-02T10:00Z"), bad)
