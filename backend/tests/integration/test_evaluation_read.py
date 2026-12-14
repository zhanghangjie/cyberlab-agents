"""US-007 / US-013: read a committed log evaluation through both R-056 routes."""
from datetime import datetime

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from test_classes import classes_api as classes_api
from test_log_end import EMPTY, END, consume, practice as practice
from test_log_session_start import log_api as log_api

from cyberlab.api.v1 import evaluations
from cyberlab.db.models.evaluations import Evaluation


async def check(send, routes, actor, status):
    for path in routes:
        reply = await send("GET", path, actor)
        assert reply.status_code == status
        error = reply.json()["error"]
        assert error["request_id"] == reply.headers["X-Request-ID"]
        assert error["code"] == {401: "UNAUTHENTICATED", 403: "FORBIDDEN",
                                 404: "NOT_FOUND", 500: "INTERNAL_ERROR"}[status]
        assert error["details"] == {}
        if status == 500:
            assert error["message"] == "Internal server error"
        assert "private-probe" not in reply.text


async def finish(practice, migrated_database, monkeypatch, submitted=True):
    send, engine, end, path, _ = practice
    session = end.removesuffix("/end") + "/evaluation"
    for actor, code in (("s1", 404), ("t1", 404), ("a1", 404), ("s2", 403), ("t2", 403)):
        await check(send, [session], actor, code)
    if submitted:
        assert (await send("POST", path, json=EMPTY)).status_code == 201
    assert (await send("POST", end, json=END)).status_code == 202
    await consume(migrated_database, engine, monkeypatch)
    async with engine.connect() as db:
        row = (await db.execute(text("SELECT * FROM evaluations"))).mappings().one()
    return send, engine, (session, "/api/v1/evaluations/" + row["evaluation_id"]), row


@pytest.mark.parametrize("submitted", [False, True])
async def test_projection_and_history(practice, migrated_database, monkeypatch, submitted):
    send, engine, routes, row = await finish(practice, migrated_database, monkeypatch, submitted)
    expected = dict(evaluation_id=row["evaluation_id"], session_id=row["session_id"], student_id="s1",
                    evaluator_teacher_id=None, confirmed_at=None, version=1, degraded=True,
                    status="auto_draft" if submitted else "missing_evidence",
                    scores=dict(practical=0 if submitted else None, innovation=None, teamwork=None, literacy=None),
                    process_penalty=float(row["process_penalty"]), weighted_total=None,
                    weights_snapshot=row["weights_snapshot"], comment_text=row["comment_text"],
                    evidence_refs=[], missing_evidence=row["evidence_refs"]["missing_items"])
    if not submitted:
        assert expected["missing_evidence"] == ["submission"]
    async with engine.begin() as db:
        before = await db.scalar(text("SELECT count(*) FROM events"))
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        await db.execute(text("UPDATE classes SET status='archived' WHERE class_id='a'"))
    for actor, code in ((None, 401), ("s2", 403), ("t2", 403)):
        await check(send, routes, actor, code)
    for actor, code in (("s1", 403), ("t1", 403), ("a1", 404)):
        await check(send, ["/api/v1/sessions/no/evaluation", "/api/v1/evaluations/no"], actor, code)
    for actor in ("s1", "a1", "t1", "t2"):
        if actor == "t2":
            async with engine.begin() as db:
                await db.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
            await check(send, routes, "t1", 403)
        for path in routes:
            reply = await send("GET", path, actor)
            assert reply.status_code == 200
            result = reply.json()
            assert datetime.fromisoformat(result.pop("created_at")) == row["created_at"]
            assert result == expected
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT count(*) FROM events")) == before
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == row


async def test_associations_and_concealment(practice, migrated_database, monkeypatch):
    send, engine, routes, _ = await finish(practice, migrated_database, monkeypatch)
    for change, undo, status in (
        ("scenarios SET kind='web_attack',image_ref='unused'", "scenarios SET kind='log_analysis',image_ref=NULL", 404),
        ("scenarios SET version=2", "scenarios SET version=1", 500),
        ("assignments SET class_id='b'", "assignments SET class_id='a'", 500),
        ("evaluations SET student_id='s2'", "evaluations SET student_id='s1'", 500),
    ):
        async with engine.begin() as db:
            assert (await db.execute(text("UPDATE " + change))).rowcount > 0
        for actor in ("s1", "s2", "t1", "t2"):
            await check(send, routes, actor, 403)
        await check(send, routes, "a1", status)
        async with engine.begin() as db:
            await db.execute(text("UPDATE " + undo))


async def test_invalid_projection_never_leaks(practice, migrated_database, monkeypatch, caplog):
    send, engine, routes, row = await finish(practice, migrated_database, monkeypatch)
    async with engine.begin() as db:
        await db.execute(text("""UPDATE evaluations SET evidence_refs=evidence_refs ||
            '{"missing_items":["timeline","remediation"],"components":["private-probe"]}'"""))
    for path in routes:
        reply = await send("GET", path, "t1")
        assert reply.json()["missing_evidence"] == ["timeline", "remediation"]
        assert "private-probe" not in reply.text
    with pytest.raises(IntegrityError, match="ck_evaluations_scores"):
        async with engine.begin() as db:
            await db.execute(text("UPDATE evaluations SET process_penalty=21"))
    for corrupt in (
        "version=2", "innovation_score=20", "practical_score=NULL",
        "comment_text=NULL", "comment_text='private-probe'", "weights_snapshot='{}'",
        """weights_snapshot='{"teamwork":0.2,"innovation":0.1,"practical":0.5,"literacy":0.20001}'""",
        "evidence_refs=NULL", "evidence_refs=evidence_refs-'event_ids'",
        """evidence_refs=evidence_refs || '{"event_ids":["private-probe"]}'""",
        """evidence_refs=evidence_refs || '{"degraded":1}'""",
        """evidence_refs=evidence_refs || '{"missing_items":["submission"]}'""",
        """evidence_refs=evidence_refs || '{"missing_items":["timeline","timeline"]}'""",
        """evidence_refs=evidence_refs || '{"missing_items":["timeline","suspicious_source"]}'""",
    ):
        async with engine.begin() as db:
            await db.exec_driver_sql("UPDATE evaluations SET " + corrupt)
        for actor, code in (("s2", 403), ("t2", 403), ("t1", 500)):
            await check(send, routes, actor, code)
        async with engine.begin() as db:
            await db.execute(Evaluation.__table__.update().values(dict(row)))
    assert "private-probe" not in caplog.text


async def test_authentication_and_card_share_one_snapshot(practice, migrated_database, monkeypatch):
    send, engine, routes, _ = await finish(practice, migrated_database, monkeypatch)
    read = evaluations.read_evaluation

    async def transfer_between_queries(db, user, key, *, by_session):
        assert await db.scalar(text("SHOW transaction_read_only")) == "on"
        async with engine.begin() as writer:
            await writer.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
        return await read(db, user, key, by_session=by_session)

    for path in routes:
        async with engine.begin() as writer:
            await writer.execute(text("UPDATE classes SET teacher_id='t1' WHERE class_id='a'"))
        with monkeypatch.context() as patch:
            patch.setattr(evaluations, "read_evaluation", transfer_between_queries)
            assert (await send("GET", path, "t1")).status_code == 200
        await check(send, [path], "t1", 403)
        assert (await send("GET", path, "t2")).status_code == 200
