"""R-117, §3.3.19: real JWT, API database role, and historical visibility."""
from base64 import urlsafe_b64encode

import httpx
import pytest
from sqlalchemy import insert, text
from test_classes import classes_api as classes_api
from test_events_sse import lab as lab
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api
from test_report_confirm import draft as draft
from test_report_generate import PROBE, rejected, report_ready as report_ready
from test_teacher_review_api import REVIEW
from test_w3_log_flow import EVENTS

from cyberlab.db.models.events import Event
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.main_api import create_app

PATH = "/api/v1/events"
CONFIRMED = "report.student_confirmed"


@pytest.fixture
async def history(lab):
    tokens = {u: create_access_token(u, "admin", 300, DUMMY_PASSWORD_HASH) for u in ("s1", "s3", "t1", "t2", "a1")}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        async def get(user, **params):
            return await client.get(PATH, params=params, headers={"Authorization": "Bearer " + tokens[user]})

        yield get


async def seed(db, key, kind, aggregate, aid, sid, actor, level, payload):
    # Include historical rows that today's writer would reject.
    return await db.scalar(insert(Event).values(event_id=key, event_type=kind, aggregate_type=aggregate,
                           aggregate_id=aid, session_id=sid, actor_id=actor, visibility=level,
                           payload_json=payload).returning(Event.seq))


def page(reply, *ids):
    assert reply.status_code == 200 and PROBE not in reply.text
    data = reply.json()
    assert [item["event_id"] for item in data["items"]] == list(ids)
    return data["next_cursor"]


async def test_scope_and_continuation(lab, history):
    engine, _ = lab
    async with engine.begin() as db:
        for sid, actor, assignment in (("sa", "s3", "aa"), ("sb", "s2", "ab")):
            data = dict(session_id=sid, assignment_id=assignment, scenario_id="sc",
                        scenario_kind="log_analysis", attempt_no=1, extension=PROBE)
            await seed(db, sid, "session.started", "session", sid, sid, actor, "student", data)
        end = await seed(db, "end", "session.completing", "session", "sa", "sa", "s3", "student",
                         dict(session_id="sa", reason="student_end"))
        await seed(db, "confirm", CONFIRMED, "report", "r", "sa", "s3", "teacher", dict(report_id="r", version=1))
    assert page(await history("s3"), "sa", "end") is None
    assert page(await history("t2"), "sb") is None
    for user, sid in (("s1", "sa"), ("s3", "sb"), ("t1", "sb"), ("a1", "unknown")):
        rejected(await history(user, session_id=sid), 403, "FORBIDDEN")
    first = await history("t1", limit=1)
    cursor = page(first, "sa")
    seq = first.json()["items"][0]["seq"]
    assert cursor == urlsafe_b64encode(f":{seq}".encode()).decode()
    assert page(await history("t1", cursor=cursor), "end", "confirm") is None
    assert page(await history("t1", cursor=cursor, after_seq=end), "confirm") is None
    filters = dict(session_id="sa", visibility="student", event_type="session.started")
    assert page(await history("a1", **filters), "sa") is None
    assert page(await history("a1", **filters, after_seq=seq)) is None
    assert page(await history("a1", **dict(filters, visibility="teacher"))) is None
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
    rejected(await history("t1", session_id="sa", cursor=cursor), 403, "FORBIDDEN")
    assert page(await history("t1", cursor=cursor)) is None
    assert page(await history("t2", session_id="sa", cursor=cursor), "end", "confirm") is None
    assert page(await history("a1", limit=1), "sa") == cursor
    async with engine.begin() as db:
        await db.execute(text("UPDATE users SET role='student' WHERE user_id='a1'"))
    assert page(await history("a1", cursor=cursor)) is None
    async with engine.begin() as db:
        await db.execute(text("UPDATE users SET status='disabled' WHERE user_id='a1'"))
    rejected(await history("a1", cursor=cursor), 403, "USER_DISABLED")


async def test_null_session_envelope_before_limit(lab, history):
    async with lab[0].begin() as db:
        data = dict(operation="class_patch", changed=True, student_ids=[])
        for key, agg, actor, level in (("wrong", "user", "a1", "admin"), ("absent", "class", None, "admin"),
                                       ("public", "class", "a1", "student"), ("audit", "class", "a1", "admin")):
            await seed(db, key, "class.admin_mutation", agg, "a", None, actor, level, data)
        await seed(db, "unlisted", "system.reconciled", "system", "a", None, "a1", "admin",
                   dict(reaped_count=0, missing_count=0, adopted_count=0, orphan_networks_reclaimed=0))
        key = "sandbox.lease_ttl_seconds"
        audits = [
            ("user.admin_mutation", "user", "s1", dict(operation="patch", changed_fields=["status"])),
            ("weight.admin_mutation", "weight_config", "w", dict(scope="class", version=1)),
            ("assignment.mutation", "assignment", "aa", dict(operation="patch", changed_fields=["title"])),
            ("system.config_revision", "system_config", key, dict(version=1, previous=3600, restored_from=None)),
            ("system.config_updated", "system_config", key, dict(config_key=key, updated_by="a1", effect_scope="snapshot")),
        ]
        for kind, agg, aid, payload in audits:
            await seed(db, kind, kind, agg, aid, None, "a1", "admin", payload)
    assert page(await history("a1", limit=6), "audit", *(row[0] for row in audits)) is None
    assert page(await history("a1", session_id="sa")) is None
    for user in ("t1", "s3"):
        assert page(await history(user)) is None


async def test_orphan_projection_validates_before_masking(lab, history):
    engine, _ = lab
    data = dict(sandbox_id="box", error_code="CLEANUP_FAILED", last_error=PROBE)
    async with engine.begin() as db:
        for key, error in (("safe", PROBE), ("bad", [PROBE])):
            await seed(db, key, "sandbox.orphaned", "sandbox", "box", "sa", None, "admin", dict(data, last_error=error))
    first = await history("a1", limit=1)
    cursor = page(first, "safe")
    assert cursor and first.json()["items"][0]["payload_json"] == dict(data, last_error="Sandbox cleanup failed")
    rejected(await history("a1", cursor=cursor), 500, "INTERNAL_ERROR")
    rejected(await history("a1"), 500, "INTERNAL_ERROR")
    assert page(await history("t1")) is None
    async with engine.connect() as db:
        assert await db.scalar(text("SELECT payload_json FROM events WHERE event_id='safe'")) == data


@pytest.mark.parametrize("user,level,version", [("s3", "student", 1), ("t1", "teacher", 2)])
async def test_invalid_confirmation(lab, history, user, level, version):
    async with lab[0].begin() as db:
        await seed(db, "bad", CONFIRMED, "report", PROBE, "sa", "s3", level, dict(report_id=PROBE, version=version))
    rejected(await history(user), 500, "INTERNAL_ERROR")


async def test_log_evidence_through_teacher_review(draft):
    send, _, _, confirm, _, grade, notices = draft
    assert (await send("POST", confirm)).status_code == 200
    route = "/api/v1/evaluations/" + grade["evaluation_id"] + "/teacher-review"
    assert (await send("POST", route, "t1", json=REVIEW)).status_code == 200
    teacher = [kind for kind in EVENTS if not kind.startswith("task.")]
    student = [kind for kind in teacher if kind != CONFIRMED]
    for user, kinds in (("s1", student), ("t1", teacher), ("a1", EVENTS)):
        reply = await send("GET", PATH, user, params=dict(session_id=grade["session_id"]))
        assert reply.status_code == 200 and "hidden-canary" not in reply.text
        assert [item["event_type"] for item in reply.json()["items"]] == kinds
        assert reply.json()["next_cursor"] is None
    assert notices == [CONFIRMED, "evaluation.teacher_reviewed", "evaluation.confirmed"]
