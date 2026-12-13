"""US-017. Real API role, authentication and administrator directory."""

import httpx
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api  # noqa: PLC0414 - register the shared fixture

from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.main_api import create_app


@pytest.fixture()
async def directory(classes_api):
    _, engine, _ = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET status='disabled' WHERE user_id='s2'"))
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        async def get(actor="a1", **params):
            claims = "teacher" if actor == "a1" else "admin"
            token = create_access_token(actor, claims, 300, DUMMY_PASSWORD_HASH)
            return await client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {token}"}, params=params)

        yield get


async def test_non_admin_cannot_manage_users(directory):
    for actor in ("s1", "s2", "t1"):
        result = await directory(actor)
        assert result.status_code == 403 and "Alice" not in result.text


async def test_admin_user_directory(directory):
    result = await directory()
    assert result.status_code == 200 and len(result.json()["items"]) == 6
    assert "password_hash" not in result.text and DUMMY_PASSWORD_HASH not in result.text
    assert "initial_password" not in result.text
    query = {"role": "student", "status": "active", "q": "02310", "limit": 1}
    first = (await directory(**query)).json()
    assert [user["user_id"] for user in first["items"]] == ["s1"] and first["next_cursor"]
    second = (await directory(**query, cursor=first["next_cursor"])).json()
    assert [user["user_id"] for user in second["items"]] == ["s3"] and second["next_cursor"] is None
    for q, ids in [("ALI", ["s1"]), ("6", ["a1"]), ("%", []), ("_", [])]:
        assert [u["user_id"] for u in (await directory(q=q)).json()["items"]] == ids
    assert (await directory(status="disabled")).json()["items"][0]["user_id"] == "s2"
    assert not (await directory(status="active", q="Bob")).json()["items"]
    for params in ({"cursor": "!"}, {"limit": 101}, {"role": "unknown"}):
        assert (await directory(**params)).status_code == 400
