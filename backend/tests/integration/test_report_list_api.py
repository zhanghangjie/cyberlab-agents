"""§3.3.16: verified report history through bearer auth and the real API role."""
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_evaluation_review_read import reviewed as reviewed
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_batch_api import mixed as mixed
from test_report_confirm import draft as draft
from test_report_generate import rejected, report_ready as report_ready

from cyberlab.db.models.events import Event

PATH = "/api/v1/reports"
EMPTY = {"items": [], "next_cursor": None}


async def page(send, actor="t1", **params):
    reply = await send("GET", PATH, actor, params=params)
    assert reply.status_code == 200 and "private-probe" not in reply.text
    return reply.json()


async def test_session_scope_before_evaluation_or_report(practice):
    send, engine, end, *_ = practice
    sid = end.split("/")[-2]
    assert await page(send, session_id=sid) == EMPTY
    for actor, params in (("s1", {}), ("t2", {"session_id": sid}), ("t1", {"class_id": "b"}),
                          ("t1", {"class_id": "unknown"}), ("t1", {"session_id": "unknown"})):
        rejected(await send("GET", PATH, actor, params=params), 403, "FORBIDDEN")
        assert await page(send, "a1", **params) == EMPTY
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET version=2"))
    rejected(await send("GET", PATH, "t1", params={"session_id": sid}), 403, "FORBIDDEN")


@pytest.mark.parametrize("forged", [True, False])
async def test_no_draft_or_unverified_confirmation(draft, forged):
    send, engine, _, _, card, grade, notices = draft
    assert await page(send) == EMPTY
    async with engine.begin() as db:
        await db.execute(text("UPDATE reports SET status='student_confirmed'"))
        if forged:
            await db.execute(Event.__table__.insert().values(
                event_id="evt_" + "6"*26, event_type="report.student_confirmed", aggregate_type="report",
                aggregate_id=card["report_id"], session_id=grade["session_id"], actor_id="s2",
                visibility="teacher", payload_json={"report_id": card["report_id"], "version": 1}))
    rejected(await send("GET", PATH, "t1"), 500, "INTERNAL_ERROR")
    assert not notices


async def versions(engine):
    async with engine.connect() as db:
        return (await db.execute(text("""
            SELECT xmin::text FROM reports UNION ALL SELECT xmin::text FROM evaluations
            UNION ALL SELECT xmin::text FROM events UNION ALL SELECT xmin::text FROM agent_tasks
            UNION ALL SELECT xmin::text FROM evaluation_revisions ORDER BY 1
        """))).all()


async def test_filter_intersection_and_no_writes(reviewed):
    send, engine, _, path, _, grade, *_, notices = reviewed
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t1' WHERE class_id='b'"))
    before = await versions(engine)
    detail = (await send("GET", path, "t1")).json()
    stamp = detail["created_at"]
    params = {"class_id": "a", "session_id": grade["session_id"], "student_id": "s1",
              "status": "student_confirmed", "from": stamp, "to": stamp}
    for actor in ("t1", "a1"):
        assert await page(send, actor, **params) == {"items": [detail], "next_cursor": None}
        for change in ({"class_id": "b"}, {"student_id": "s2"}, {"status": "draft"},
                       {"status": "teacher_reviewed"}, {"status": "archived"}):
            assert await page(send, actor, **(params | change)) == EMPTY
    for bad in ({"limit": 0}, {"limit": 101}, {"class_id": ""}, {"student_id": " "}, {"session_id": "\0"},
                {"from": "2026-01-01"}, {"from": "2026-01-02T00:00Z", "to": "2026-01-01T00:00Z"},
                {"status": "unknown"}, {"cursor": "!"}):
        reply = await send("GET", PATH, "t1", params=bad)
        assert reply.status_code == 400 and reply.json()["error"]["code"] == "VALIDATION_ERROR"
    assert not notices and await versions(engine) == before
    async with engine.begin() as db:
        await db.execute(text("UPDATE agent_tasks SET output_json=NULL WHERE task_kind='report_draft'"))
    rejected(await send("GET", PATH, "t1"), 500, "INTERNAL_ERROR")


@pytest.mark.parametrize("report_ready", [False, True], indirect=True)
async def test_ties_transfer_and_off_page_damage(reviewed, mixed):
    send, engine, *_, notices = reviewed
    async with engine.begin() as db:
        await db.execute(text("UPDATE reports SET created_at=(SELECT min(created_at) FROM reports)"))
        await db.execute(text("UPDATE classes SET status='archived' WHERE class_id='a'"))
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    details = [(await send("GET", path, "t1")).json() for path in mixed[1]]
    details.sort(key=lambda item: item["report_id"], reverse=True)
    assert await page(send) == {"items": details, "next_cursor": None}
    first = await page(send, limit=1)
    assert first["items"] == details[:1] and (cursor := first["next_cursor"])
    assert await page(send, "t2", cursor=cursor) == EMPTY
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
    assert await page(send, cursor=cursor) == EMPTY
    rejected(await send("GET", PATH, "t1", params={"cursor": cursor, "class_id": "a"}), 403, "FORBIDDEN")
    assert await page(send, "t2", cursor=cursor) == {"items": details[1:], "next_cursor": None}
    async with engine.begin() as db:
        await db.execute(text("UPDATE reports SET markdown_text='private-probe' WHERE report_id=:rid"),
                         {"rid": details[1]["report_id"]})
    assert await page(send, "t2", limit=1) == first
    rejected(await send("GET", PATH, "t2", params={"cursor": cursor}), 500, "INTERNAL_ERROR")
    rejected(await send("GET", PATH, "a1"), 500, "INTERNAL_ERROR")
    assert not notices


@pytest.mark.parametrize("reviewed", ["binding", "duplicate", "old", "no_event"], indirect=True)
async def test_binding_excluded_but_bad_evidence_rejected(reviewed, request):
    send, *_ = reviewed
    for actor in ("t1", "a1"):
        if request.node.callspec.params["reviewed"] == "binding":
            assert await page(send, actor) == EMPTY
        else:
            rejected(await send("GET", PATH, actor), 500, "INTERNAL_ERROR")


async def test_filtered_draft_cannot_hide_duplicate_version(reviewed, mixed):
    send, engine, _, _, _, grade, *_, notices = reviewed
    params = {"status": "student_confirmed"}
    assert len((await page(send, **params))["items"]) == 2
    async with engine.begin() as db:
        await db.execute(text("""
            INSERT INTO reports(report_id,session_id,evaluation_id,student_id,version,status)
            VALUES (:rid,:sid,:eid,'s1',2,'draft')
        """), {"rid": "rpt_" + "6" * 26, "sid": grade["session_id"], "eid": grade["evaluation_id"]})
    for actor in ("t1", "a1"):
        rejected(await send("GET", PATH, actor, params=params), 500, "INTERNAL_ERROR")
    assert not notices
