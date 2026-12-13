"""Class API through the real PostgreSQL role and bearer authentication."""

import asyncio
import re

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from cyberlab.api import deps
from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.db.models.events import Event
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.events.store import append_event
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
        app = create_app()
        monkeypatch.setattr(bus, "SessionFactory", deps._session_factory)
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            async def request(method, user_id, path="", *, headers=(), **kwargs):
                if user_id is not None:
                    claims_role = "student" if user_id == "a1" else "admin"
                    token = create_access_token(user_id, claims_role, 300, DUMMY_PASSWORD_HASH)
                    headers = [("Authorization", f"Bearer {token}"), *headers]
                url = "/api/v1/classes" + (f"/{path}" if path else "")
                return await client.request(method, url, headers=headers, **kwargs)

            async def get(user_id, path="", *, expected=200, **params):
                response = await request("GET", user_id, path, params=params)
                assert response.status_code == expected
                return response.json()

            yield get, engine, request
    finally:
        await engine.dispose()


def _ids(page, key="class_id"):
    return [item[key] for item in page["items"]]


async def test_class_reads_scoped_to_db_role(classes_api):
    get, engine, _ = classes_api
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
    get, _, _ = classes_api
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


_NAME = " " + "\U0001f642" * 126 + " "
_TERM = "\U0001f642" * 32


def test_class_create_and_shared_routes_openapi():
    spec = create_app().openapi()
    assert "201" in spec["paths"]["/api/v1/classes"]["post"]["responses"]
    assert "patch" in spec["paths"]["/api/v1/classes/{class_id}"]
    assert "post" in spec["paths"]["/api/v1/classes/{class_id}/members"]
    assert "delete" in spec["paths"]["/api/v1/classes/{class_id}/members/{student_id}"]
    schema = spec["components"]["schemas"]["ClassCreateRequest"]
    assert schema["required"] == ["name"]
    assert {"type": "null"} in schema["properties"]["term"]["anyOf"]
    assert {"type": "string", "maxLength": 32} in schema["properties"]["term"]["anyOf"]


async def test_class_create_persists_teacher_and_nullable_term(classes_api):
    _, engine, request = classes_api
    for body in ({"name": "A"}, {"name": _NAME, "term": None}, {"name": "B", "term": _TERM}):
        response = await request("POST", "t1", json=body)
        assert response.status_code == 201
        created = response.json()
        class_id = created["class_id"]
        assert re.fullmatch(r"cls_[0-7][0-9A-HJKMNP-TV-Z]{25}", class_id)
        expected = (body["name"], "t1", body.get("term"), "active")
        assert tuple(created[key] for key in ("name", "teacher_id", "term", "status")) == expected
        async with engine.connect() as connection:
            stored = await connection.execute(
                text("SELECT name,teacher_id,term,status FROM classes WHERE class_id=:id"), {"id": class_id}
            )
            assert tuple(stored.one()) == expected


async def test_class_patch_preserves_omitted_fields_and_clears_term(classes_api):
    _, engine, request = classes_api
    cases = (
        ("t1", {"name": "A", "term": _TERM}, ("A", _TERM, "active")),
        ("t1", {"name": _NAME}, (_NAME, _TERM, "active")),
        ("a1", {"status": "archived"}, (_NAME, _TERM, "archived")),
        ("t1", {"term": None}, (_NAME, None, "archived")),
    )
    for user_id, body, expected in cases:
        response = await request("PATCH", user_id, "a", json=body)
        assert response.status_code == 200
        assert tuple(response.json()[key] for key in ("name", "term", "status")) == expected
        async with engine.connect() as connection:
            stored = await connection.execute(text("SELECT name,term,status FROM classes WHERE class_id='a'"))
            assert tuple(stored.one()) == expected


async def test_class_write_errors_leave_database_unchanged(classes_api):
    _, engine, request = classes_api
    async with engine.connect() as connection:
        queries = ("SELECT * FROM classes ORDER BY class_id", "SELECT count(*) FROM events")
        before = [(await connection.execute(text(query))).all() for query in queries]
        for method, path in (("POST", ""), ("PATCH", "a")):
            valid = {"name": "Renamed"}
            for headers in ([("Idempotency-Key", "")], [("IDEMPOTENCY-KEY", "sensitive-value")],
                            [("iDeMpOtEnCy-KeY", ""), ("Idempotency-Key", "sensitive-value")]):
                rejected = await request(method, "t1", path, json=valid, headers=headers)
                assert rejected.status_code == 400 and rejected.json()["error"]["code"] == "VALIDATION_ERROR"
                assert "sensitive-value" not in rejected.text
            for body in ({"name": ""}, {"name": None}, {"name": _NAME + "x"},
                         {**valid, "term": _TERM + "x"}, {**valid, "status": None},
                         {"name": "A\0B"}, {**valid, "term": "A\0B"}):
                rejected = await request(method, "t1", path, json=body)
                assert rejected.status_code == 400 and rejected.json()["error"]["code"] == "VALIDATION_ERROR"
        headers = [("Idempotency-Key", "")]
        for method, user_id, path, status, code in (
            ("POST", None, "", 401, "UNAUTHENTICATED"), ("POST", "a1", "", 403, "FORBIDDEN"),
            ("POST", "s1", "", 403, "FORBIDDEN"), ("PATCH", "s1", "a", 403, "FORBIDDEN"),
            ("PATCH", "t1", "b", 403, "FORBIDDEN"), ("PATCH", "t1", "missing", 403, "FORBIDDEN"),
            ("PATCH", "a1", "missing", 404, "NOT_FOUND"),
        ):
            rejected = await request(method, user_id, path, json=valid, headers=headers)
            assert rejected.status_code == status and rejected.json()["error"]["code"] == code
        after = [(await connection.execute(text(query))).all() for query in queries]
        assert after == before


async def test_member_errors_leave_database_unchanged(classes_api):
    _, engine, request = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET status='disabled' WHERE user_id='s2'"))
        await conn.execute(text("INSERT INTO class_members (class_id,student_id,status) "
                                "VALUES ('b','s1','active'), ('b','s3','removed')"))

    async def snapshot():
        async with engine.connect() as conn:
            queries = ("SELECT * FROM classes ORDER BY class_id", "SELECT count(*) FROM events",
                       "SELECT * FROM class_members ORDER BY class_id,student_id")
            return [(await conn.execute(text(query))).all() for query in queries]

    before = await snapshot()
    for invalid in ("s3", "t1", "s2", "unknown"):
        rejected = await request("POST", "t1", "a/members", json={"student_ids": ["s3", invalid]})
        assert rejected.status_code == 400 and rejected.json()["error"]["code"] == "VALIDATION_ERROR"
    headers = [("Idempotency-Key", ""), ("IDEMPOTENCY-KEY", "sensitive-value")]
    for method, suffix in (("POST", "/members"), ("DELETE", "/members/s1")):
        body = {"student_ids": ["s3"]} if method == "POST" else None
        for user, path, status in (("t2", "a", 403), ("t2", "missing", 403), ("s1", "a", 403),
                                   ("a1", "missing", 404), ("t1", "a", 400), ("a1", "b", 400)):
            for values in (headers[:1], headers[1:], headers):
                error = await request(method, user, path + suffix, headers=values, json=body)
                assert error.status_code == status and "sensitive-value" not in error.text
                expected = {400: "VALIDATION_ERROR", 403: "FORBIDDEN", 404: "NOT_FOUND"}
                assert error.json()["error"]["code"] == expected[status]
    for owner, active in (("t2", "t1"), ("a1", "a1")):
        missing = await request("DELETE", active, "a/members/missing")
        assert missing.status_code == 404 and missing.json()["error"]["code"] == "NOT_FOUND"
        for key in ("s1", "s3", "missing"):
            conflict = await request("DELETE", owner, f"b/members/{key}")
            assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "CONFLICT"
        assert (await request("POST", owner, "b/members", json={"student_ids": ["s3"]})).status_code == 409
    assert await snapshot() == before


async def test_member_batch_concurrency_and_timestamps(classes_api):
    get, _, request = classes_api
    created = await request("POST", "t1", json={"name": "New"})
    path = created.json()["class_id"] + "/members"

    async def add():
        result = await request("POST", "t1", path, json={"student_ids": ["s1", "s2"]})
        assert result.status_code == 200
        return {item["student_id"]: item for item in result.json()}

    first, concurrent = await asyncio.gather(add(), add())
    assert first.keys() == {"s1", "s2"} and first == concurrent == await add()
    for item in first.values():
        assert item["status"] == "active" and item["removed_at"] is None
    for attempt in range(2):
        result = await request("DELETE", "t1", path + "/s1")
        assert result.status_code == 204 and not result.content
        removed = (await get("t1", path, status="removed"))["items"]
        if not attempt:
            assert removed[0]["removed_at"] is not None
            original = [{**first["s1"], "status": "removed", "removed_at": removed[0]["removed_at"]}]
        assert removed == original
    assert await add() == first

async def test_admin_mutations(classes_api, monkeypatch):
    _, engine, request = classes_api
    calls = []
    async with engine.connect() as reader:
        async def missed(seq):
            calls.append(await reader.scalar(text("SELECT seq FROM events WHERE seq=:n"), {"n": seq}))
            return "missed"

        monkeypatch.setattr(bus, "notify_committed", missed)
        assert (await request("PATCH", "t1", "a", json={"term": "T"})).status_code == 200
        for method, path, body in (("PATCH", "a", {"name": "N"}), ("POST", "a/members", {"student_ids": ["s1", "s3"]}),
                                   ("DELETE", "a/members/s1", None)):
            for _ in range(2):
                assert (await request(method, "a1", path, json=body)).is_success
        rows = (await reader.execute(text("SELECT * FROM events ORDER BY seq"))).all()
        assert calls == [row.seq for row in rows] and len(rows) == 3
        for row, (op, ids) in zip(rows, [("class_patch", []), ("members_add", ["s3"]), ("member_remove", ["s1"])], strict=True):
            assert (row.event_type, row.visibility, row.actor_id) == ("class.admin_mutation", "admin", "a1")
            assert (row.aggregate_type, row.aggregate_id, row.session_id) == ("class", "a", None)
            assert row.payload_json == {"operation": op, "changed": True, "student_ids": ids}
        async with deps._session_factory.begin() as tx:
            with pytest.raises(ValueError):
                await append_event(tx, Event(event_type=row.event_type, aggregate_type="class", aggregate_id="a",
                                         actor_id="a1", visibility="teacher", payload_json=row.payload_json))


@pytest.mark.parametrize("committed", [True, False])
async def test_admin_commit_failure(classes_api, monkeypatch, committed):
    _, engine, request = classes_api
    calls = []
    monkeypatch.setattr(bus, "notify_committed", calls.append)
    class FaultSession(deps._session_factory.class_):
        async def commit(self):
            if committed:
                await super().commit()
            raise RuntimeError("commit failed")

    monkeypatch.setattr(deps, "_session_factory", async_sessionmaker(engine, class_=FaultSession))
    with pytest.raises(RuntimeError, match="commit failed"):
        await request("PATCH", "a1", "a", json={"name": "N"})
    async with engine.connect() as reader:
        assert not calls and await reader.scalar(text("SELECT count(*) FROM events")) == int(committed)
        assert await reader.scalar(text("SELECT name FROM classes WHERE class_id='a'")) == ("N" if committed else "Class A")


@pytest.mark.parametrize("restore", [True, False])
async def test_role_change_serializes_with_class_creation(classes_api, monkeypatch, restore):
    _, engine, request = classes_api
    barrier = asyncio.Barrier(2)
    lock = UsersRepository.lock_users

    async def race(self, *ids):
        await barrier.wait()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", race)
    token = create_access_token("a1", "admin", 300, DUMMY_PASSWORD_HASH)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        create, change = await asyncio.wait_for(asyncio.gather(
            request("PATCH", "a1", "b", json={"status": "active"}) if restore
            else request("POST", "t2", json={"name": "Race"}),
            client.patch("/api/v1/admin/users/t2", headers={"Authorization": f"Bearer {token}"},
                         json={"role": "student"}),
        ), 10)
    outcomes = {(200, 409), (409, 200)} if restore else {(201, 409), (403, 200)}
    assert (create.status_code, change.status_code) in outcomes
    async with engine.connect() as conn:
        role = await conn.scalar(text("SELECT role FROM users WHERE user_id='t2'"))
        count = await conn.scalar(text("SELECT count(*) FROM classes WHERE teacher_id='t2' AND status='active'"))
        assert (role, count) in {("student", 0), ("teacher", 1)}


async def test_class_restore_after_teacher_role_change(classes_api):
    _, engine, request = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE users SET role='student' WHERE user_id='t2'"))
    result = await request("PATCH", "a1", "b", json={"status": "active"})
    assert result.status_code == 409 and result.json()["error"]["code"] == "CONFLICT"
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT status FROM classes WHERE class_id='b'")) == "archived"
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


@pytest.mark.parametrize("role,status,rotated,code", [
    ("teacher", "active", False, 403), ("admin", "disabled", False, 403), ("admin", "active", True, 401),
])
async def test_restore_rechecks_actor_after_lock(classes_api, monkeypatch, role, status, rotated, code):
    _, engine, request = classes_api
    acquiring = asyncio.Event()
    lock = UsersRepository.lock_users

    async def observe(self, *ids):
        acquiring.set()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", observe)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE users SET role=:role,status=:status,password_hash=:digest WHERE user_id='a1'"),
                             {"role": role, "status": status, "digest": "rotated" if rotated else DUMMY_PASSWORD_HASH})
        task = asyncio.create_task(request("PATCH", "a1", "b", json={"status": "active"}))
        await asyncio.wait_for(acquiring.wait(), 5)
    assert (await asyncio.wait_for(task, 5)).status_code == code
    async with engine.connect() as reader:
        assert await reader.scalar(text("SELECT status FROM classes WHERE class_id='b'")) == "archived"
        assert await reader.scalar(text("SELECT count(*) FROM events")) == 0


async def test_concurrent_admin_membership_audit(classes_api):
    _, engine, request = classes_api
    started = asyncio.get_running_loop().time()
    async with asyncio.timeout(10):
        for method, suffix, body, status in (("POST", "", {"student_ids": ["s3"]}, 200),
                                              ("DELETE", "/s3", None, 204)):
            writes = [request(method, "a1", "a/members" + suffix, json=body) for _ in range(2)]
            responses = await asyncio.gather(*writes)
            assert [response.status_code for response in responses] == [status, status]
    async with engine.connect() as reader:
        row = await reader.execute(text("SELECT status, removed_at FROM class_members WHERE class_id='a' AND student_id='s3'"))
        state, removed_at = row.one()
        assert state == "removed" and removed_at is not None
        events = (await reader.execute(text("SELECT * FROM events ORDER BY seq"))).all()
        for event, op in zip(events, ["members_add", "member_remove"], strict=True):
            assert (event.event_type, event.actor_id, event.aggregate_id) == ("class.admin_mutation", "a1", "a")
            assert event.payload_json == {"operation": op, "changed": True, "student_ids": ["s3"]}
        elapsed = asyncio.get_running_loop().time() - started
        print(f"Membership writes=4 mutations={len(events)} elapsed_ms={elapsed*1000:.1f}")
