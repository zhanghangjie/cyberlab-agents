"""US-017. Real API role, authentication and administrator directory."""

import secrets

import httpx
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api  # noqa: PLC0414 - register the shared fixture

from cyberlab.common.config import ConfigService
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH, verify_password
from cyberlab.events import bus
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


@pytest.fixture()
async def manage(classes_api, migrated_database):
    app = create_app()
    service = ConfigService(migrated_database.role_urls["cyberlab_api"])
    await service.start()
    app.state.config_service = service
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            async def request(actor="a1", method="POST", path="", *, headers=(), **kwargs):
                token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
                return await client.request(method, "/api/v1/admin/users" + path,
                                            headers=[("Authorization", f"Bearer {token}"), *headers], **kwargs)

            yield request
    finally:
        await service.stop()


NEW = {"username": "007", "display_name": "Test", "role": "student", "student_no": "008"}


async def test_admin_create_user_returns_initial_password_once(manage, classes_api, monkeypatch):
    _, engine, _ = classes_api
    calls = []

    async def notify(seq):
        async with engine.connect() as reader:
            calls.append(await reader.scalar(text("SELECT seq FROM events WHERE seq=:n"), {"n": seq}))
        return "missed"

    monkeypatch.setattr(bus, "notify_committed", notify)
    response = await manage(json=NEW)
    assert response.status_code == 201 and response.headers["cache-control"] == "no-store"
    data = response.json()
    user, secret = data["user"], data["initial_password"]
    assert user["user_id"].startswith("usr_") and user["must_change_password"] and len(secret) >= 12
    assert user["student_no"] == "008" and user["username"] == "007" and "password_hash" not in user
    async with engine.connect() as conn:
        digest = await conn.scalar(text("SELECT password_hash FROM users WHERE username='007'"))
        assert digest.startswith("$argon2id$") and verify_password(digest, secret)
        event = (await conn.execute(text("SELECT * FROM events"))).one()
        assert calls == [event.seq] and event.event_type == "user.admin_mutation"
        assert (event.actor_id, event.aggregate_id, event.visibility) == ("a1", user["user_id"], "admin")
        assert event.aggregate_type == "user" and event.session_id is None
        assert event.payload_json == {"operation": "create", "changed_fields": []}
    specified = secrets.token_urlsafe(24)
    explicit = await manage(json=NEW | {"username": "009", "student_no": None, "initial_password": specified})
    assert explicit.status_code == 201 and explicit.json()["initial_password"] is None
    assert specified not in explicit.text


async def test_admin_create_invalid_username_returns_400(manage, monkeypatch):
    assert (await manage("t1", json=NEW)).status_code == 403
    assert (await manage(json=NEW, headers=[("Idempotency-Key", "")])).status_code == 400
    for invalid in ({"username": "１２"}, {"username": "2" * 16}, {"display_name": ""}, {"email": "a" * 129}):
        assert (await manage(json=NEW | invalid)).status_code == 400
    monkeypatch.setattr(ConfigService, "get_int", lambda _self, _key: 129)
    rejected = await manage(json=NEW)
    assert rejected.status_code == 422 and rejected.json()["error"]["code"] == "INVALID_PASSWORD"


async def test_admin_create_duplicate_username_returns_409(manage, classes_api):
    _, engine, _ = classes_api
    for conflict in ({"username": "1"}, {"student_no": "0231001"}):
        response = await manage(json=NEW | conflict)
        assert response.status_code == 409 and response.json()["error"]["code"] == "USER_EXISTS"
        assert "initial_password" not in response.text
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM users")) == 6
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


async def test_admin_user_change_is_audited(manage, classes_api, monkeypatch):
    _, engine, _ = classes_api
    calls = []

    async def reject(*_):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(bus, "notify_committed", calls.append)
    monkeypatch.setattr("cyberlab.api.v1.admin_users.append_event", reject)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        await manage(json=NEW)
    async with engine.connect() as conn:
        assert not calls and await conn.scalar(text("SELECT count(*) FROM users")) == 6
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0
