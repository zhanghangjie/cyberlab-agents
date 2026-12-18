"""§3.3.15 registered class evaluation route, isolated PostgreSQL and real auth."""
from base64 import urlsafe_b64encode

import pytest
from sqlalchemy import event, text
from test_classes import classes_api as classes_api
from test_evaluation_batch_api import EID, second_review
from test_evaluation_read import check
from test_evaluation_review_read import reviewed as reviewed
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import rejected, report_ready as report_ready

from cyberlab.db.models.evaluations import Evaluation

PATH = "/api/v1/classes/a/evaluations"
EMPTY = {"items": [], "next_cursor": None}


async def page(send, actor="t1", path=PATH, **params):
    response = await send("GET", path, actor, params=params)
    assert response.status_code == 200 and "private-probe" not in response.text
    return response.json()


@pytest.mark.parametrize("report_ready", [True, False], indirect=True)
async def test_history_filters_and_scope(report_ready):
    send, engine, _, row, _, notices = report_ready
    detail = (await send("GET", "/api/v1/evaluations/" + row["evaluation_id"], "t1")).json()
    assert detail["scores"]["practical"] == (0 if row["status"] == "auto_draft" else None)
    expected = {"items": [detail], "next_cursor": None}
    async with engine.begin() as db:
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        await db.execute(text("UPDATE classes SET status='archived' WHERE class_id='a'"))
        before = await db.scalar(text("SELECT count(*) FROM events"))
    unknown = "/api/v1/classes/unknown/evaluations"
    for actor in ("s1", "t2"):
        await check(send, [PATH, unknown], actor, 403)
    await check(send, [unknown], "t1", 403)
    await check(send, [unknown], "a1", 404)
    stamp = row["created_at"].isoformat()
    params = {"from": stamp, "to": stamp, "student_id": "s1", "status": row["status"]}
    for actor in ("t1", "a1"):
        assert await page(send, actor, **params) == expected
        for change in ({"student_id": "s2"}, {"status": "teacher_reviewed"}, {"status": "archived"},
                       {"from": "2099-01-01T00:00Z", "to": "2100-01-01T00:00Z"}):
            assert await page(send, actor, **(params | change)) == EMPTY
    assert not notices
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT count(*) FROM events")) == before
        assert (await db.execute(text("SELECT * FROM evaluations"))).mappings().one() == row


async def test_ties_reassignment_and_corrupt_lookahead(report_ready):
    send, engine, _, grade, _, _ = report_ready
    low = grade["evaluation_id"][:-26] + "0"*26
    async with engine.begin() as db:
        await db.execute(text("""
            INSERT INTO sessions(session_id,student_id,class_id,assignment_id,scenario_id,scenario_version,status)
            SELECT 'tie','s2',class_id,assignment_id,scenario_id,scenario_version,status FROM sessions WHERE session_id=:sid
        """), {"sid": grade["session_id"]})
        await db.execute(Evaluation.__table__.insert().values(dict(grade, evaluation_id=low,
                                                                   session_id="tie", student_id="s2")))
    first = await page(send, limit=1)
    assert [item["evaluation_id"] for item in first["items"]] == [grade["evaluation_id"]]
    assert (cursor := first["next_cursor"])
    assert await page(send, "t2", path="/api/v1/classes/b/evaluations", cursor=cursor) == EMPTY
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
    rejected(await send("GET", PATH, "t1", params={"cursor": cursor}), 403, "FORBIDDEN")
    last = await page(send, "t2", cursor=cursor)
    assert [item["evaluation_id"] for item in last["items"]] == [low] and last["next_cursor"] is None
    async with engine.begin() as db:
        await db.execute(text("UPDATE evaluations SET comment_text='private-probe' WHERE session_id='tie'"))
    assert await page(send, "t2", limit=1) == first
    await check(send, [PATH], "t2", 500)
    rejected(await send("GET", PATH, "a1", params={"cursor": cursor}), 500, "INTERNAL_ERROR")


async def test_excluded_rows_and_invalid_filters(report_ready):
    send, engine, *_ = report_ready
    for bad in ({"limit": 0}, {"limit": 101}, {"student_id": "  "}, {"student_id": "\0"},
                {"from": "2026-01-01T00:00"}, {"from": "2026-01-02T00:00Z", "to": "2026-01-01T00:00Z"},
                {"status": "invalid"}, {"cursor": "!"}, {"cursor": urlsafe_b64encode(b":bad|id").decode()}):
        response = await send("GET", PATH, "t1", params=bad)
        assert response.status_code == 400 and response.json()["error"]["code"] == "VALIDATION_ERROR"
    for damage, restore in (
        ("evaluations SET student_id='s2'", "evaluations SET student_id='s1'"),
        ("assignments SET class_id='b'", "assignments SET class_id='a'"),
        ("scenarios SET version=2", "scenarios SET version=1"),
        ("sessions SET status='active'", "sessions SET status='completed'"),
        ("scenarios SET kind='web_attack',image_ref='unused'", "scenarios SET kind='log_analysis',image_ref=NULL"),
    ):
        async with engine.begin() as db:
            assert (await db.execute(text("UPDATE " + damage))).rowcount > 0
        for actor in ("t1", "a1"):
            assert await page(send, actor) == EMPTY
        async with engine.begin() as db:
            await db.execute(text("UPDATE " + restore))


async def test_confirmed_projection(reviewed):
    send, engine, paths, _, _, grade, *_, notices = reviewed
    detail = (await send("GET", paths[0], "t1")).json()
    assert detail["version"] == 2
    assert await page(send, status="confirmed") == {"items": [detail], "next_cursor": None}
    await second_review(engine, grade)
    calls = []
    def record(*args):
        calls.append(1)
    event.listen(engine.sync_engine, "before_cursor_execute", record)
    try:
        first = await page(send, limit=1)
        count = len(calls)
        both = await page(send, limit=2)
        assert count > 0 and len(calls) == 2 * count
    finally:
        event.remove(engine.sync_engine, "before_cursor_execute", record)
    assert first["items"] == both["items"][:1] and first["next_cursor"] and both["next_cursor"] is None
    assert [r["evaluation_id"] for r in both["items"]] == sorted([EID, grade["evaluation_id"]], reverse=True)
    async with engine.begin() as db:
        await db.execute(text("UPDATE reports SET markdown_text=NULL WHERE evaluation_id=:eid"),
                         {"eid": both["items"][1]["evaluation_id"]})
    assert await page(send, limit=1) == first
    await check(send, [PATH], "t1", 500)
    assert not notices


@pytest.mark.parametrize("reviewed", ["old", "duplicate", "report", "missing_report", "no_event", "binding"], indirect=True)
async def test_reject_corrupt_confirmed_page(reviewed):
    send, *_, notices = reviewed
    for actor in ("t1", "a1"):
        await check(send, [PATH], actor, 500)
    assert not notices
