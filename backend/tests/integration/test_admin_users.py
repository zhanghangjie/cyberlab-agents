"""US-017. Real API role, authentication and administrator directory."""

import asyncio
import secrets

import httpx
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api  # noqa: PLC0414 - register the shared fixture

from cyberlab.common.config import ConfigService
from cyberlab.common.db.repositories.users import UsersRepository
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

            request.client = client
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


async def test_admin_patch_actual_changes_only(manage, classes_api):
    _, engine, _ = classes_api
    body = {"status": "disabled", "display_name": "Alice", "email": "test@example.org"}
    updated = await manage(method="PATCH", path="/s1", json=body)
    assert updated.status_code == 200 and updated.json()["student_no"] == "0231001"
    assert updated.json()["status"] == "disabled"
    for unchanged in ({}, body):
        assert (await manage(method="PATCH", path="/s1", json=unchanged)).json() == updated.json()
    cleared = await manage(method="PATCH", path="/s1", json={"email": None, "student_no": None})
    assert cleared.json()["email"] is None and cleared.json()["student_no"] is None
    assert (await manage(method="PATCH", path="/s3", json={"role": "teacher"})).json()["role"] == "teacher"
    async with engine.connect() as conn:
        rows = (await conn.execute(text("SELECT * FROM events ORDER BY seq"))).all()
        assert [r.aggregate_id for r in rows] == ["s1", "s1", "s3"]
        assert [r.payload_json for r in rows] == [
            {"operation": "patch", "changed_fields": fields}
            for fields in (["email", "status"], ["email", "student_no"], ["role"])
        ]


async def test_admin_patch_rejections(manage, classes_api):
    _, engine, _ = classes_api
    body = {"role": "teacher"}
    assert (await manage("t1", "PATCH", "/unknown", json=body)).status_code == 403
    assert (await manage(method="PATCH", path="/unknown", json=body)).status_code == 404
    for key in ("role", "display_name", "status", "username", "password_hash", "auth_provider"):
        assert (await manage(method="PATCH", path="/s1", json={key: None})).status_code == 400
    for invalid in ({"email": "a\0b"}, {"student_no": ""}, {"display_name": "a" * 65}):
        assert (await manage(method="PATCH", path="/s1", json=invalid)).status_code == 400
    for path, conflict in [("/s1", body), ("/t1", {"role": "student"}), ("/a1", body),
                           ("/a1", {"status": "disabled"}), ("/s1", {"student_no": "0231003"})]:
        assert (await manage(method="PATCH", path=path, json=conflict)).status_code == 409
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0
        assert await conn.scalar(text("SELECT status FROM users WHERE user_id='a1'")) == "active"


@pytest.mark.parametrize("change", [{"role": "teacher"}, {"status": "disabled"}])
async def test_admin_rechecks_after_mutual_revocation(manage, classes_api, monkeypatch, change):
    _, engine, _ = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role='admin' WHERE user_id='s3'"))
    lock = UsersRepository.lock_users
    barrier = asyncio.Barrier(2)

    async def race(self, *ids):
        await barrier.wait()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", race)
    responses = await asyncio.wait_for(asyncio.gather(
        manage("a1", "PATCH", "/s3", json=change), manage("s3", "PATCH", "/a1", json=change),
    ), 10)
    assert sorted(r.status_code for r in responses) == [200, 403]
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 1
        assert await conn.scalar(text("SELECT count(*) FROM users WHERE role='admin' AND status='active'")) == 1


async def test_role_change_serializes_with_member_add(manage, classes_api):
    _, engine, request = classes_api
    add, change = await asyncio.wait_for(asyncio.gather(
        request("POST", "t1", "a/members", json={"student_ids": ["s3"]}),
        manage(method="PATCH", path="/s3", json={"role": "teacher"}),
    ), 10)
    assert (add.status_code, change.status_code) in {(200, 409), (400, 200)}
    async with engine.connect() as conn:
        row = await conn.execute(text("SELECT u.role, m.status FROM users u JOIN class_members m "
                                      "ON u.user_id=m.student_id WHERE m.student_id='s3' AND m.class_id='a'"))
        assert tuple(row.one()) in {("teacher", "removed"), ("student", "active")}


async def test_reset_csv_account(manage, classes_api):
    _, engine, _ = classes_api
    client = manage.client
    teacher = create_access_token("t1", "teacher", 300, DUMMY_PASSWORD_HASH)
    csv = b"student_no,display_name,username,email\n009813,A,,"
    imported = await client.post("/api/v1/classes/a/members/import", files={"file": ("members.csv", csv)},
                                 headers={"Authorization": f"Bearer {teacher}"})
    old = imported.json()["rows"][0]["initial_password"]

    async def login(secret):
        return await client.post("/api/v1/auth/login", json={"username": "009813", "password": secret})

    before = (await login(old)).json()
    async with engine.connect() as conn:
        target = await conn.scalar(text("SELECT user_id FROM users WHERE student_no='009813'"))
    reset = await manage(path=f"/{target}/reset-password")
    assert reset.status_code == 200 and reset.headers["cache-control"] == "no-store"
    temporary = reset.json()["initial_password"]
    assert len(temporary) >= 12 and temporary != old
    assert (await login(old)).status_code == 401
    stale = {"Authorization": "Bearer " + before["access_token"]}
    assert (await client.get("/api/v1/auth/me", headers=stale)).status_code == 401
    current = (await login(temporary)).json()
    assert current["must_change_password"]
    headers = {"Authorization": "Bearer " + current["access_token"]}
    blocked = await client.get("/api/v1/classes", headers=headers)
    assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "PASSWORD_CHANGE_REQUIRED"
    async with engine.connect() as conn:
        event = (await conn.execute(text("SELECT * FROM events"))).one()
        assert event.aggregate_id == target and event.actor_id == "a1"
        assert event.payload_json == {"operation": "reset_password", "changed_fields": []}
        digest = await conn.scalar(text("SELECT password_hash FROM users WHERE user_id=:id"), {"id": target})
        assert digest.startswith("$argon2id$") and verify_password(digest, temporary)


async def test_reset_policy(manage, classes_api, monkeypatch):
    _, engine, _ = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET auth_provider='oidc', password_hash=NULL WHERE user_id='s3'"))
        await conn.execute(text("UPDATE users SET status='disabled' WHERE user_id='s1'"))
    path = "/s1/reset-password"
    for actor, target, status in [("t1", "unknown", 403), ("a1", "unknown", 404), ("a1", "a1", 409), ("a1", "s3", 409)]:
        assert (await manage(actor, path=f"/{target}/reset-password")).status_code == status
    assert (await manage(path=path, headers=[("Idempotency-Key", "")])).status_code == 400
    with monkeypatch.context() as policy:
        policy.setattr(ConfigService, "get_int", lambda *_: 129)
        assert (await manage(path=path)).status_code == 422
    response = await manage(path=path)
    assert response.status_code == 200 and response.json()["user"]["status"] == "disabled"
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 1
        assert await conn.scalar(text("SELECT status FROM users WHERE user_id='s1'")) == "disabled"


@pytest.mark.parametrize("actor_change,expected", [(True, 403), (False, 409)])
async def test_reset_after_concurrent_change(manage, classes_api, monkeypatch, actor_change, expected):
    _, engine, _ = classes_api
    lock = UsersRepository.lock_users
    pending = asyncio.Event()

    async def observe(self, *ids):
        pending.set()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", observe)
    async with engine.begin() as writer:
        if actor_change:
            await writer.execute(text("UPDATE users SET role='teacher' WHERE user_id='a1'"))
        else:
            await writer.execute(text("UPDATE users SET password_hash='rotated' WHERE user_id='s1'"))
        task = asyncio.create_task(manage(path="/s1/reset-password"))
        await asyncio.wait_for(pending.wait(), 5)
    assert (await asyncio.wait_for(task, 5)).status_code == expected
    async with engine.connect() as conn:
        digest = await conn.scalar(text("SELECT password_hash FROM users WHERE user_id='s1'"))
        assert digest == (DUMMY_PASSWORD_HASH if actor_change else "rotated")
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


async def test_reset_audit_rollback(manage, classes_api, monkeypatch):
    _, engine, _ = classes_api
    calls = []

    async def reject(*_):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(bus, "notify_committed", calls.append)
    monkeypatch.setattr("cyberlab.api.v1.admin_users.append_event", reject)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        await manage(path="/s1/reset-password")
    async with engine.connect() as conn:
        assert not calls and await conn.scalar(text("SELECT count(*) FROM events")) == 0
        assert await conn.scalar(text("SELECT password_hash FROM users WHERE user_id='s1'")) == DUMMY_PASSWORD_HASH
