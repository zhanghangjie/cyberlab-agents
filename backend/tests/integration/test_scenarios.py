"""Scenario reads against migrated PostgreSQL with the API role."""
import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from test_classes import classes_api as classes_api

from cyberlab.common.db.repositories.scenarios import ScenariosRepository
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.main_api import create_app


@pytest.fixture
async def scenarios(classes_api):
    _, engine, _ = classes_api
    async with engine.begin() as writer:
        await writer.execute(text("""
            INSERT INTO scenarios (scenario_id, code, name, kind, status, spec_json, image_ref)
            SELECT id, code, name, kind, status,
                   '{"public":{"title":"Visible"},"hidden":{"text":"Private"},"runtime":{"port": 123}}'::jsonb, image
            FROM (VALUES
              ('a1', 'LOG_1', 'Alpha 100%', 'log_analysis', 'published', NULL),
              ('b1', 'LOGX1', 'Beta', 'web_attack', 'published', 'synthetic-image'),
              ('c1', 'fresh', 'New', 'log_analysis', 'published', NULL),
              ('d1', 'draft', 'Draft', 'log_analysis', 'draft', NULL),
              ('e1', 'other', 'Foreign', 'log_analysis', 'published', NULL)
            ) AS s(id, code, name, kind, status, image)
        """))
        await writer.execute(text("""
            INSERT INTO assignments (assignment_id, class_id, scenario_id, assigned_by, status) VALUES
              ('x1', 'a', 'a1', 't1', 'active'), ('x2', 'a', 'a1', 't1', 'active'),
              ('x3', 'a', 'b1', 't1', 'active'), ('x4', 'a', 'd1', 't1', 'active'),
              ('x5', 'b', 'e1', 't2', 'active')
        """))
    async with AsyncSession(engine) as reader:
        yield ScenariosRepository(reader), engine


async def test_student_scenario_projection_search_and_scope(scenarios):
    repo, _ = scenarios

    async def ids(**filters):
        return [row.scenario_id for row in await repo.list("s1", "student", **filters)]

    assert await ids(q="") == ["a1", "b1"]
    assert await ids(q="ALpHa") == ["a1"]
    assert await ids(q="log") == ["a1", "b1"]
    assert await ids(q="_") == ["a1"]
    assert await ids(q="%") == ["a1"]
    assert await ids(kind="web_attack", q="log", after="a1") == ["b1"]
    assert await ids(kind="web_attack", q="alpha") == []
    assert await ids(limit=1) == ["a1"]
    assert await ids(after="a1", limit=1) == ["b1"]
    for target in ("c1", "d1", "e1", "missing"):
        assert await repo.get("s1", "student", target) is None
    detail = await repo.get("s1", "student", "b1")
    assert detail == (await repo.list("s1", "student", kind="web_attack"))[0]
    assert detail.image_ref is None and detail.public_spec == {"title": "Visible"}
    assert set(detail) == {"scenario_id", "code", "name", "kind", "version", "status", "public_spec",
                           "target_skills", "image_ref", "created_at", "updated_at"}
    assert await repo.list("s1", "teacher") is None
    assert await repo.get("s1", "admin", "d1") is None


async def test_teacher_first_assignment_and_admin_scope(scenarios):
    repo, _ = scenarios
    assert [r.scenario_id for r in await repo.list("t1", "teacher")] == ["a1", "b1", "c1", "e1"]
    assert (await repo.get("t1", "teacher", "c1")).public_spec == {"title": "Visible"}
    assert (await repo.get("t1", "teacher", "b1")).image_ref == "synthetic-image"
    assert await repo.get("t1", "teacher", "d1") is None
    assert [r.scenario_id for r in await repo.list("a1", "admin")] == ["a1", "b1", "e1"]
    assert await repo.list("a1", "admin", status="draft") == []
    assert (await repo.get("a1", "admin", "d1")).status == "draft"
    assert await repo.get("a1", "admin", "missing") is None


@pytest.mark.parametrize("revoke", [
    "UPDATE class_members SET status='removed' WHERE student_id='s1'",
    "UPDATE classes SET status='archived' WHERE class_id='a'",
    "UPDATE assignments SET status='closed' WHERE assignment_id='x3'",
    "UPDATE assignments SET due_at=now() WHERE assignment_id='x3'",
    "UPDATE scenarios SET status='retired' WHERE scenario_id='b1'",
])
async def test_student_scenario_revocation_on_next_page_and_detail(scenarios, revoke):
    repo, engine = scenarios
    first = await repo.list("s1", "student", limit=1)
    assert first[0].scenario_id == "a1"
    assert await repo.get("s1", "student", "b1") is not None
    async with engine.begin() as writer:
        result = await writer.execute(text(revoke))
        assert result.rowcount == 1
    assert await repo.list("s1", "student", after=first[0].scenario_id) == []
    assert await repo.get("s1", "student", "b1") is None


@pytest.mark.parametrize("revoke", [
    "UPDATE users SET status='disabled' WHERE user_id='a1'",
    "UPDATE users SET role='student' WHERE user_id='a1'",
])
async def test_scenarios_recheck_admin_identity(scenarios, revoke):
    repo, engine = scenarios
    first = await repo.list("a1", "admin", limit=1)
    assert first[0].scenario_id == "a1"
    assert await repo.get("a1", "admin", "d1") is not None
    async with engine.begin() as writer:
        assert (await writer.execute(text(revoke))).rowcount == 1
    assert await repo.list("a1", "admin", after=first[0].scenario_id) is None
    assert await repo.get("a1", "admin", "d1") is None


@pytest.fixture
async def scenario_api(scenarios):
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        async def get(actor, suffix="", *, expected=200, **params):
            headers = {}
            if actor:
                token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
                headers["Authorization"] = f"Bearer {token}"
            response = await client.get("/api/v1/scenarios" + suffix, headers=headers, params=params)
            assert response.status_code == expected
            return response.json()

        yield get


async def test_scenario_api_search_projection_and_revocation(scenario_api, scenarios):
    get = scenario_api
    first = await get("s1", q="loG", limit=1)
    assert [item["scenario_id"] for item in first["items"]] == ["a1"]
    cursor = first["next_cursor"]
    assert cursor and cursor != "a1"
    second = await get("s1", q="log", kind="web_attack", cursor=cursor, limit=1)
    detail = await get("s1", "/b1")
    assert second == {"items": [detail], "next_cursor": None}
    assert detail["image_ref"] is None and detail["public_spec"] == {"title": "Visible"}
    assert set(detail) == {"scenario_id", "code", "name", "kind", "version", "status", "public_spec",
                           "target_skills", "image_ref", "created_at", "updated_at"}
    async with scenarios[1].begin() as writer:
        await writer.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    assert await get("s1", cursor=cursor) == {"items": [], "next_cursor": None}
    await get("s1", "/b1", expected=403)


async def test_scenario_api_roles_and_validation(scenario_api):
    get = scenario_api
    await get(None, expected=401)
    await get(None, "/a1", expected=401)
    assert (await get("t1", "/c1"))["scenario_id"] == "c1"
    for actor, target in (("s1", "/c1"), ("t1", "/d1")):
        denied = await get(actor, status="published", expected=400)
        assert denied["error"]["code"] == "VALIDATION_ERROR"
        errors = [(await get(actor, path, expected=403))["error"] for path in (target, "/missing")]
        for error in errors:
            error.pop("request_id")
        assert errors[0] == errors[1] and errors[0]["code"] == "FORBIDDEN"
    assert await get("a1", status="draft") == {"items": [], "next_cursor": None}
    assert (await get("a1", "/d1"))["status"] == "draft"
    assert (await get("a1", "/missing", expected=404))["error"]["code"] == "NOT_FOUND"
    for params in ({"kind": "other"}, {"cursor": "!"}, {"limit": 101}, {"status": "other"}):
        assert (await get("a1", expected=400, **params))["error"]["code"] == "VALIDATION_ERROR"
