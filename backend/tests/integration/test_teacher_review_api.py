"""R-059 teacher review through the registered HTTP app and real log worker."""
import json

import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import rejected, report_ready as report_ready

MANUAL = dict(innovation=80, teamwork=80, literacy=80)
REVIEW = dict(manual_scores=MANUAL, expected_version=1, comment_text="已核实，表现良好。")


@pytest.mark.parametrize("report_ready", [True, False], indirect=True)
async def test_review_freezes_original_evidence(draft):
    send, engine, report, confirm, card, grade, events = draft
    eid = grade["evaluation_id"]
    detail = "/api/v1/evaluations/" + eid
    route = detail + "/teacher-review"
    missing = grade["practical_score"] is None
    body = dict(REVIEW, practical_score=80, comment_text="证据不足，已人工补评。") if missing else REVIEW
    key = [("Idempotency-Key", "initial-review:" + eid)]
    rejected(await send("POST", route, "t1", json=body), 409, "REPORT_NOT_CONFIRMED")
    assert (await send("POST", confirm)).status_code == 200
    for actor in ("s1", "s2", "t2", "a1"):
        rejected(await send("POST", route, actor, json=body), 403, "FORBIDDEN")
    rejected(await send("POST", route, None, json=body), 401, "UNAUTHENTICATED")
    rejected(await send("POST", "/api/v1/evaluations/no/teacher-review", "t1", json=body), 403, "FORBIDDEN")
    assert events == ["report.student_confirmed"]
    reply = await send("POST", route, "t1", json=body, headers=key)
    assert reply.status_code == 200
    result = reply.json()
    assert result["version"] == 2 and result["status"] == "confirmed" and result["confirmed_at"]
    assert result["scores"] == dict(MANUAL, practical=80 if missing else 0)
    assert result["evaluator_teacher_id"] == "t1" and result["comment_text"] == body["comment_text"]
    assert result["weighted_total"] == (80 if missing else 40)
    assert result["missing_evidence"] == card["missing_evidence"]
    for path in (detail, report.removesuffix("/report") + "/evaluation"):
        for actor in ("s1", "t1", "a1"):
            assert (await send("GET", path, actor)).json() == result
    assert (await send("GET", report)).json() == card | {"report_status": "student_confirmed"}
    rejected(await send("POST", route, "t1", json=body, headers=key), 409, "EVALUATION_VERSION_CONFLICT")
    rejected(await send("POST", route, "t1", json=dict(body, expected_version=2)), 409, "EVALUATION_LOCKED")
    assert events == ["report.student_confirmed", "evaluation.teacher_reviewed", "evaluation.confirmed"]
    async with engine.connect() as db:
        rev = (await db.execute(text("SELECT * FROM evaluation_revisions"))).one()
        assert rev.old_scores_json["scores"]["practical"] == (None if missing else 0)
        assert rev.new_scores_json["scores"] == result["scores"]
        assert await db.scalar(text("SELECT count(*) FROM agent_tasks")) == 2
        payload = dict(evaluation_id=eid, version=2, weighted_total=result["weighted_total"])
        assert (await db.execute(text("""
            SELECT payload_json FROM events WHERE aggregate_type='evaluation' AND aggregate_id=:eid
            AND event_type IN ('evaluation.teacher_reviewed','evaluation.confirmed') ORDER BY seq
        """), dict(eid=eid))).scalars().all() == [dict(payload, revision_kind="initial_review"), payload]


async def test_invalid_review_never_echoes_or_writes(draft, caplog):
    send, engine, _, confirm, _, grade, events = draft
    assert (await send("POST", confirm)).status_code == 200
    route = "/api/v1/evaluations/" + grade["evaluation_id"] + "/teacher-review"
    headers = [("Content-Type", "application/json")]
    raw = json.dumps(REVIEW)
    invalid = [raw.replace('"innovation": 80', '"innovation": ' + token) for token in (
        "NaN", "Infinity", "true", '"80"', "null", "-0.01", "100.01", "1e-400",
        "80.0000000000000000000000000001", '79, "innovation": 80')]
    invalid += ['{"comment_text":"private-probe",' + raw[1:], '{"private-probe":1,' + raw[1:]]
    invalid.append(json.dumps(dict(REVIEW, comment_text="private-probe")).encode().replace(
        b"private-probe", b"private-probe\xff"))
    for body in invalid:
        reply = await send("POST", route, "t1", content=body, headers=headers)
        rejected(reply, 400, "VALIDATION_ERROR")
        assert "innovation" not in reply.text
    for change in (dict(practical_score=0), dict(practical_score=90), dict(comment_text="private-probe"),
                   dict(comment_text="证据不足，已人工补评。"), dict(comment_text=REVIEW["comment_text"] + " "),
                   dict(manual_scores=dict(MANUAL, **{"private-probe": 80})),
                   *[dict(expected_version=v) for v in (True, "1", 1.0, 0, -1)]):
        rejected(await send("POST", route, "t1", json=REVIEW | change), 400, "VALIDATION_ERROR")
    key = "initial-review:" + grade["evaluation_id"]
    for values in ([""], ["private-probe"], [key, key]):
        keys = [("Idempotency-Key", v) for v in values]
        rejected(await send("POST", route, "t1", json=REVIEW, headers=keys), 400, "VALIDATION_ERROR")
        rejected(await send("POST", route, "t2", json=REVIEW, headers=keys), 403, "FORBIDDEN")
    assert events == ["report.student_confirmed"] and "private-probe" not in caplog.text
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
        assert not await db.scalar(text("SELECT count(*) FROM evaluation_revisions"))


@pytest.mark.parametrize("report_ready", [False], indirect=True)
async def test_explicit_zero_and_notice_loss(draft, monkeypatch):
    from cyberlab.events import bus

    send, engine, _, confirm, _, grade, events = draft
    route = "/api/v1/evaluations/" + grade["evaluation_id"] + "/teacher-review"
    body = dict(REVIEW, comment_text="证据不足，已人工补评。")
    assert (await send("POST", confirm)).status_code == 200
    for invalid in (body, dict(body, practical_score=None), dict(REVIEW, practical_score=0)):
        rejected(await send("POST", route, "t1", json=invalid), 400, "VALIDATION_ERROR")
    assert events == ["report.student_confirmed"]
    observed = []

    async def notify(seq):
        async with engine.connect() as db:
            observed.append((await db.execute(text("""
                SELECT event_type, (SELECT version FROM evaluations), (SELECT count(*) FROM evaluation_revisions)
                FROM events WHERE seq=:seq
            """), dict(seq=seq))).one())
        if len(observed) == 1:
            raise RuntimeError("notice unavailable")

    monkeypatch.setattr(bus, "notify_committed", notify)
    payload = dict(body, practical_score=0)
    reply = await send("POST", route, "t1", json=payload)
    assert reply.status_code == 200 and reply.json()["scores"]["practical"] == 0
    assert reply.json()["missing_evidence"] == ["submission"]
    rejected(await send("POST", route, "t1", json=payload), 409, "EVALUATION_VERSION_CONFLICT")
    assert observed == [("evaluation.teacher_reviewed", 2, 1), ("evaluation.confirmed", 2, 1)]


async def test_report_status_alone_is_not_student_confirmation(draft):
    send, engine, _, _, _, grade, events = draft
    async with engine.begin() as db:
        await db.execute(text("UPDATE reports SET status='student_confirmed'"))
    route = "/api/v1/evaluations/" + grade["evaluation_id"] + "/teacher-review"
    rejected(await send("POST", route, "t1", json=REVIEW), 500, "INTERNAL_ERROR")
    async with engine.connect() as db:
        assert not events and not await db.scalar(text("SELECT count(*) FROM evaluation_revisions"))
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == grade
