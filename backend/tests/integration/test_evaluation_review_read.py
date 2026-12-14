"""R-059: independently seeded review records, never an HTTP review substitute."""
import json
from datetime import datetime

import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import rejected, report_ready as report_ready

REV = "rev_" + "3" * 26


@pytest.fixture
async def reviewed(draft, request):
    send, engine, report, confirm, card, grade, events = draft
    damage = getattr(request, "param", None)
    paths = (report.removesuffix("/report") + "/evaluation", "/api/v1/evaluations/" + grade["evaluation_id"])
    for path in paths:
        before = (await send("GET", path)).json()
        assert before["version"] == 1 and before["weighted_total"] is None
    if damage == "no_event":
        async with engine.begin() as db:
            await db.execute(text("UPDATE reports SET status='student_confirmed'"))
    else:
        assert (await send("POST", confirm)).status_code == 200
    missing = grade["practical_score"] is None
    comment = "证据不足，已人工补评。" if missing else "已核实，表现良好。"
    old = dict(version=1, status=grade["status"], comment_text=grade["comment_text"],
               scores=dict(practical=None if missing else 0, innovation=None, teamwork=None, literacy=None),
               weighted_total=None, process_penalty=float(grade["process_penalty"]),
               weights_snapshot=grade["weights_snapshot"])
    new = dict(old, version=2, status="confirmed", comment_text=comment,
               scores=dict(practical=80 if missing else 0, innovation=80, teamwork=80, literacy=80),
               weighted_total=80 if missing else 40)
    if damage == "old":
        old["scores"]["practical"] = 10
    if damage == "extra":
        new["private-probe"] = "private-probe"
    if damage == "type":
        old["version"] = True
    if damage == "total":
        new["weighted_total"] = 41
    if damage == "template":
        new["comment_text"] = "private-probe"
    if damage == "penalty":
        old["process_penalty"] = 17
    if damage == "weight":
        new["weights_snapshot"] = dict(grade["weights_snapshot"], teamwork=0)
    async with engine.begin() as db:
        updated = await db.scalar(text("""
            UPDATE evaluations SET version=2,status='confirmed',evaluator_teacher_id='t1',
                practical_score=:p,innovation_score=80,teamwork_score=80,literacy_score=80,
                weighted_total=:total,comment_text=:comment,confirmed_at=clock_timestamp() RETURNING confirmed_at
        """), dict(p=new["scores"]["practical"], total=new["weighted_total"], comment=new["comment_text"]))
        if damage != "absent":
            for rid in ([REV, "rev_" + "4" * 26] if damage == "duplicate" else [REV]):
                await db.execute(text("""
                    INSERT INTO evaluation_revisions(revision_id,evaluation_id,teacher_id,revision_kind,
                        old_scores_json,new_scores_json,created_at)
                    VALUES (:rid,:eid,:teacher,'initial_review',CAST(:old AS jsonb),CAST(:new AS jsonb),:at)
                """), dict(rid=rid, eid=grade["evaluation_id"], teacher="t2" if damage == "teacher" else "t1",
                           old=json.dumps(old), new=json.dumps(new), at=updated))
        if damage == "report":
            await db.execute(text("UPDATE reports SET markdown_text='private-probe'"))
        if damage == "missing_report":
            await db.execute(text("DELETE FROM reports"))
        if damage == "binding":
            await db.execute(text("UPDATE reports SET student_id='s2'"))
    events.clear()
    return send, engine, paths, report, card, grade, new, updated, events


@pytest.mark.parametrize("report_ready", [True, False], indirect=True)
async def test_three_historical_views(reviewed):
    send, engine, paths, report, card, grade, new, updated, events = reviewed
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t2',status='archived' WHERE class_id='a'"))
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    for actor in ("s1", "t2", "a1"):
        original = await send("GET", report, actor)
        assert original.status_code == 200 and original.json() == card | {"report_status": "student_confirmed"}
        for path in paths:
            reply = await send("GET", path, actor)
            assert reply.status_code == 200
            result = reply.json()
            assert datetime.fromisoformat(result.pop("confirmed_at")) == updated
            assert datetime.fromisoformat(result.pop("created_at")) == grade["created_at"]
            assert result == dict(new, student_id="s1", evaluator_teacher_id="t1",
                                  evaluation_id=grade["evaluation_id"], session_id=grade["session_id"],
                                  missing_evidence=card["missing_evidence"], degraded=True, evidence_refs=[])
    for actor in ("s2", "t1"):
        for path in (*paths, report):
            rejected(await send("GET", path, actor), 403, "FORBIDDEN")
    assert not events


@pytest.mark.parametrize("reviewed", [
    "old", "extra", "type", "total", "template", "penalty", "weight", "absent", "teacher",
    "duplicate", "no_event", "report", "missing_report", "binding",
], indirect=True)
async def test_integrity_after_authorization(reviewed, request, caplog):
    send, engine, paths, report, *_, events = reviewed
    binding = request.node.callspec.params["reviewed"] == "binding"
    for path in (*paths, report):
        rejected(await send("GET", path, "s2"), 403, "FORBIDDEN")
        rejected(await send("GET", path, "a1"), 500, "INTERNAL_ERROR")
        for actor in ("t1", "s1"):
            rejected(await send("GET", path, actor), 403 if binding else 500,
                     "FORBIDDEN" if binding else "INTERNAL_ERROR")
    assert not events and "private-probe" not in caplog.text
