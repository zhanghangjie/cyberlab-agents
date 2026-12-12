"""Class reads through the real API PostgreSQL role and bearer authentication."""

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from cyberlab.api import deps
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.main_api import create_app


@pytest.fixture()
async def classes_api(migrated_database, monkeypatch):
    engine = create_async_engine(migrated_database.role_urls["cyberlab_api"])
    monkeypatch.setattr(deps, "_session_factory", async_sessionmaker(engine))
    try:
        async with engine.begin() as connection:
            assert await connection.scalar(text("SELECT current_user")) == "cyberlab_api"
            await connection.execute(text("""
                INSERT INTO users (user_id, username, role, display_name, student_no, password_hash)
                VALUES ('t1','1','teacher','Teacher One',NULL,:hash), ('t2','2','teacher','Teacher Two',NULL,:hash),
                       ('s1','3','student','Alice','0231001',:hash), ('s2','4','student','Bob',NULL,:hash),
                       ('s3','5','student','Carol','0231003',:hash), ('a1','6','admin','Admin',NULL,:hash)
            """), {"hash": DUMMY_PASSWORD_HASH})
            await connection.execute(text("INSERT INTO classes (class_id,name,teacher_id,status) "
                                          "VALUES ('a','Class A','t1','active'), ('b','Class B','t2','archived')"))
            await connection.execute(text("INSERT INTO class_members (class_id,student_id,status) "
                                          "VALUES ('a','s1','active'), ('a','s2','active'), ('a','s3','removed')"))
        transport = httpx.ASGITransport(app=create_app())
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            async def get(user_id, path="", *, expected=200, **params):
                claims_role = "student" if user_id == "a1" else "admin"
                token = create_access_token(user_id, claims_role, 300, DUMMY_PASSWORD_HASH)
                url = "/api/v1/classes" + (f"/{path}" if path else "")
                response = await client.get(url, params=params, headers={"Authorization": f"Bearer {token}"})
                assert response.status_code == expected
                return response.json()

            yield get, engine
    finally:
        await engine.dispose()


def _ids(page, key="class_id"):
    return [item[key] for item in page["items"]]


async def test_class_reads_scoped_to_db_role(classes_api):
    get, engine = classes_api
    for user, view in (("t1", "teacher"), ("s1", "student"), ("a1", None)):
        expected = ["a", "b"] if user == "a1" else ["a"]
        assert _ids(await get(user)) == expected
        assert (await get(user, "a"))["term"] is None
        if view:
            assert _ids(await get(user, role_view=view)) == expected
        invalid = "teacher" if view != "teacher" else "student"
        for role in (invalid, "admin", ""):
            assert (await get(user, expected=400, role_view=role))["error"]["code"] == "VALIDATION_ERROR"
    assert (await get("a1", "b"))["status"] == "archived"
    assert (await get("a1", "missing", expected=404))["error"]["code"] == "NOT_FOUND"
    assert _ids(await get("a1", status="archived")) == ["b"]
    first = await get("a1", limit=1)
    second = await get("a1", limit=1, cursor=first["next_cursor"])
    assert _ids(first) == ["a"] and _ids(second) == ["b"] and second["next_cursor"] is None
    assert (await get("t1", cursor="!", expected=400))["error"]["code"] == "VALIDATION_ERROR"
    async with engine.begin() as connection:
        await connection.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    assert _ids(await get("s1")) == []
    assert (await get("s1", "a", expected=403))["error"]["code"] == "FORBIDDEN"


async def test_class_members_scoped_to_teacher(classes_api):
    get, _ = classes_api
    for user, paths in (("t1", ("b", "b/members")), ("s1", ("b", "a/members", "b/members"))):
        for path in paths:
            unknown = "missing/members" if path.endswith("/members") else "missing"
            errors = [(await get(user, candidate, expected=403))["error"] for candidate in (path, unknown)]
            for error in errors:
                error.pop("request_id")
            assert errors[0] == errors[1] and errors[0]["code"] == "FORBIDDEN"
    assert (await get("a1", "missing/members", expected=404))["error"]["code"] == "NOT_FOUND"
    assert _ids(await get("a1", "a/members"), "student_id") == ["s1", "s2"]
    first = await get("t1", "a/members", limit=1)
    assert first["items"][0]["student_no"] == "0231001"
    second = await get("t1", "a/members", limit=1, cursor=first["next_cursor"])
    assert _ids(second, "student_id") == ["s2"] and second["next_cursor"] is None
    for q in ("310", "lic"):
        assert _ids(await get("t1", "a/members", q=q), "student_id") == ["s1"]
    assert _ids(await get("t1", "a/members", q="%"), "student_id") == []
    removed = await get("t1", "a/members", status="removed", q="aro")
    assert _ids(removed, "student_id") == ["s3"]
