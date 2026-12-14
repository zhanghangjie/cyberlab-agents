"""GET /sessions through the registered route, real bearer auth and PostgreSQL."""
import hashlib
from base64 import urlsafe_b64encode

from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_session_start import KEY, START, log_api as log_api, set_limit


async def create(send, assignment, student="s1", key=KEY):
    response = await send("POST", START, student, json={"assignment_id": assignment, "client_request_id": key})
    assert response.status_code == 202
    return response.json()["session"]


async def page(send, actor="s1", **params):
    response = await send("GET", START, actor, params=params)
    assert response.status_code == 200
    assert KEY.strip() not in response.text and hashlib.sha256(KEY.encode()).hexdigest() not in response.text
    assert "flag_digest" not in response.text and "client_request_digest" not in response.text
    return response.json()


async def test_teacher_confirms_published_assignment_start(log_api):
    send, engine, (first, second) = log_api
    original = await create(send, first)
    other = await create(send, first, "s2")
    filters = dict(student_id="s1", class_id="a", assignment_id=first, status="active")
    expected = {"items": [original], "next_cursor": None}
    assert await page(send, "t1", **filters) == expected
    assert await page(send, "s1", student_id="s2") == expected
    assert (await page(send, "a1", student_id="s2"))["items"] == [other]
    assert len((await page(send, "a1"))["items"]) == 2
    for changed in ({"student_id": "unknown"}, {"assignment_id": second}, {"status": "completed"}):
        assert await page(send, "t1", **(filters | changed)) == {"items": [], "next_cursor": None}
    for actor in ("s1", "a1"):
        assert (await page(send, actor, class_id="missing"))["items"] == []
    assert (await send("GET", START, None)).status_code == 401

    async with engine.begin() as writer:
        await writer.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
        await writer.execute(text("UPDATE classes SET status='archived' WHERE class_id='a'"))
    assert await page(send, "t1", **filters) == expected
    assert await page(send, "s1", **filters) == expected


async def test_teacher_scope_and_mismatched_assignment(log_api):
    send, engine, (first, _) = log_api
    await create(send, first)
    assert (await page(send, "t2", student_id="s1"))["items"] == []
    for field, foreign in (("class_id", "a"), ("assignment_id", first)):
        errors = []
        for value in (foreign, "unknown"):
            result = await send("GET", START, "t2", params={"student_id": "s1", field: value})
            assert result.status_code == 403
            error = result.json()["error"]
            assert error["code"] == "FORBIDDEN"
            errors.append((error["message"], error.get("details")))
        assert errors[0] == errors[1]
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE assignments SET class_id='b' WHERE assignment_id=:a"), {"a": first})
    for actor in ("t1", "t2", "s1"):
        assert (await page(send, actor, student_id="s1"))["items"] == []
    assert len((await page(send, "a1"))["items"]) == 1


async def test_ties_endpoints_and_reauthorization_on_next_page(log_api):
    send, engine, (first, second) = log_api
    await set_limit(send, 2)
    ids = [(await create(send, first))["session_id"], (await create(send, second, key="second-key"))["session_id"]]
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE sessions SET created_at='2026-01-01T00:00:00Z'"))
    bounds = {"from": "2026-01-01T08:00:00+08:00", "to": "2026-01-01T00:00:00Z"}
    params = dict(student_id="s1", limit=1, **bounds)
    first_page = await page(send, "t1", **params)
    assert [row["session_id"] for row in first_page["items"]] == [max(ids)]
    cursor = first_page["next_cursor"]
    assert cursor
    following = await page(send, "t1", cursor=cursor, **params)
    assert [row["session_id"] for row in following["items"]] == [min(ids)]
    assert following["next_cursor"] is None
    assert not (await page(send, to="2025-12-31T23:59:59Z"))["items"]
    assert not (await page(send, **{"from": "2026-01-01T00:00:01Z"}))["items"]
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE classes SET teacher_id='t2' WHERE class_id='a'"))
    assert (await page(send, "t1", cursor=cursor, **params))["items"] == []
    assert await page(send, "t2", cursor=cursor, **params) == following
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE users SET status='disabled' WHERE user_id='t2'"))
    denied = await send("GET", START, "t2", params=params | {"cursor": cursor})
    assert denied.status_code == 403 and denied.json()["error"]["code"] == "USER_DISABLED"


async def test_bad_list_parameters(log_api):
    send, _, _ = log_api
    invalid = [
        {"from": "2026-01-01T00:00:00+01:70"}, {"to": "2026-01-01T00:00:00-0060"},
        {"from": "2026-01-01T00:00:00+24:00"}, {"to": "2026-01-01T00:00:00+00:00:60"},
        {"cursor": urlsafe_b64encode(b":2026-01-01T00:00:00+01:70|id").decode()},
        {"status": "unknown"}, {"from": "2026-01-01T00:00:00"}, {"to": "0"},
        {"from": "2026-01-02T00:00:00Z", "to": "2026-01-01T00:00:00Z"},
        {"limit": 0}, {"limit": 101}, {"cursor": "!"}, {"cursor": urlsafe_b64encode(b":bad|id").decode()},
    ]
    for params in [{}, {"student_id": ""}, *({"student_id": "s1", **item} for item in invalid)]:
        response = await send("GET", START, "t1", params=params)
        assert response.status_code == 400 and response.json()["error"]["code"] == "VALIDATION_ERROR"
