import asyncio

import pytest
import test_classes
from sqlalchemy import text

from cyberlab.common.config import ConfigService
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.domain.auth.password import verify_password
from cyberlab.events import bus

classes_api = test_classes.classes_api
HEADER = b"student_no,display_name,username,email\n"


@pytest.fixture(autouse=True)
async def config(migrated_database, monkeypatch):
    app = test_classes.create_app()
    service = ConfigService(migrated_database.role_urls["cyberlab_api"])
    await service.start()
    app.state.config_service = service
    monkeypatch.setattr(test_classes, "create_app", lambda: app)
    try:
        yield service
    finally:
        await service.stop()


async def send(request, data, actor="a1", group="a", **kwargs):
    return await request("POST", actor, f"{group}/members/import", files={"file": ("m.csv", HEADER + data)}, **kwargs)


async def test_csv_existing_member_is_skipped(classes_api):
    _, engine, request = classes_api
    data = b"0231001,A,,\n0231003,C,,\n090,D,,\n091,E,3,\n092,F,1,\n0231003,Q,,"
    response = await send(request, data)
    result = response.json()
    assert response.headers["cache-control"] == "no-store"
    assert [result[k] for k in ("total_rows", "created", "added", "skipped", "failed")] == [6, 1, 1, 1, 3]
    assert [r["code"] for r in result["rows"]] == [
        "ALREADY_MEMBER", None, None, "USER_EXISTS", "USER_EXISTS", "DUPLICATE_STUDENT_NO"]
    secret = result["rows"][2]["initial_password"]
    async with engine.connect() as conn:
        account = (await conn.execute(text("SELECT * FROM users WHERE username='090'"))).one()
        assert account.must_change_password and verify_password(account.password_hash, secret)
        assert len(secret) >= 12 and account.password_hash.startswith("$argon2id$")
        payload = await conn.scalar(text("SELECT payload_json FROM events"))
        assert payload == {"operation": "members_add", "student_ids": ["s3", account.user_id], "changed": True}
        retry = (await send(request, data)).json()
        assert retry["skipped"] == 3 and all(r["initial_password"] is None for r in retry["rows"])
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 1


async def test_csv_refusals(classes_api):
    _, engine, request = classes_api
    for actor, group, status in [("t2", "a", 403), ("t2", "unknown", 403), ("s1", "a", 403),
                                 ("t2", "b", 409), ("a1", "unknown", 404)]:
        assert (await send(request, b"090,A,,", actor, group)).status_code == status
    assert (await send(request, b"090,A,,", headers=[("Idempotency-Key", "")])).status_code == 400
    for files in ([], [("file", HEADER)] * 2, [("file", b"bad")], [("file", HEADER + b"090,A,," + b"\n" * 501)]):
        response = await request("POST", "a1", "a/members/import", files=files)
        assert response.status_code == 422 and response.json()["error"]["code"] == "CSV_IMPORT_FAILED"
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM users")) == 6
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


async def test_csv_concurrent_creation(classes_api, monkeypatch):
    _, engine, request = classes_api
    async with engine.begin() as conn:
        await conn.execute(text("UPDATE classes SET status='active' WHERE class_id='b'"))
    repo = ClassesRepository
    barrier = asyncio.Barrier(2)
    original = repo.insert_student

    async def simultaneously(self, row, digest):
        await barrier.wait()
        return await original(self, row, digest)

    monkeypatch.setattr(repo, "insert_student", simultaneously)
    responses = await asyncio.wait_for(asyncio.gather(
        send(request, b"090,A,,", "t1"), send(request, b"090,A,,", "t2", "b")), 15)
    rows = [response.json()["rows"][0] for response in responses]
    assert sorted(row["status"] for row in rows) == ["created", "failed"]
    loser = next(row for row in rows if row["status"] == "failed")
    assert loser["code"] == "USER_EXISTS" and loser["initial_password"] is None
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM users")) == 7
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


async def test_csv_audit_atomicity(classes_api, monkeypatch):
    _, engine, request = classes_api
    calls = []
    async with engine.connect() as reader:
        async def notify(seq):
            calls.append(await reader.scalar(text("SELECT seq FROM events WHERE seq=:n"), {"n": seq}))
            return "missed"

        monkeypatch.setattr(bus, "notify_committed", notify)
        with monkeypatch.context() as fault:
            async def reject(*args):
                raise RuntimeError("audit unavailable")

            fault.setattr("cyberlab.api.v1.classes.append_event", reject)
            with pytest.raises(RuntimeError, match="audit unavailable"):
                await send(request, b"090,A,,\n0231003,B,,")
        assert not calls and await reader.scalar(text("SELECT count(*) FROM users")) == 6
        assert await reader.scalar(text("SELECT count(*) FROM class_members WHERE status='active'")) == 2
        assert (await send(request, b"090,A,,")).json()["created"] == 1
        assert len(calls) == 1 and calls[0] is not None


async def test_csv_near_limit_new_accounts(classes_api):
    _, engine, request = classes_api
    size = 490
    numbers = [f"8800{i:04d}" for i in range(size)]
    data = "".join(f"{number},Synthetic {i},,\n" for i, number in enumerate(numbers)).encode()
    started = asyncio.get_running_loop().time()
    response = await send(request, data)
    elapsed = asyncio.get_running_loop().time() - started
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    result = response.json()
    counts = [result[key] for key in ("total_rows", "created", "added", "skipped", "failed")]
    print(f"CSV rows={counts[0]} created={counts[1]} failed={counts[4]} elapsed_s={elapsed:.3f}")
    assert counts == [size, size, 0, 0, 0]
    statuses = [(row["student_no"], row["status"]) for row in result["rows"]]
    assert statuses == [(number, "created") for number in numbers]
    async with engine.connect() as reader:
        persisted = await reader.execute(text("""
            SELECT u.user_id, u.student_no FROM users u JOIN class_members m ON u.user_id=m.student_id
            WHERE u.role='student' AND u.status='active' AND u.must_change_password
              AND u.password_hash LIKE '$argon2id$%' AND u.student_no=ANY(CAST(:numbers AS text[]))
              AND m.class_id='a' AND m.status='active' ORDER BY u.student_no
        """), {"numbers": numbers})
        rows = persisted.all()
        assert len(rows) == size and [row.student_no for row in rows] == numbers
        audit = (await reader.execute(text("""
            SELECT payload_json FROM events WHERE event_type='class.admin_mutation'
              AND aggregate_id='a' AND actor_id='a1' AND visibility='admin'
        """))).scalar_one()
        assert audit == {"operation": "members_add", "student_ids": [row.user_id for row in rows], "changed": True}


@pytest.mark.parametrize("minimum", [25, 128])
async def test_csv_obeys_current_password_policy(classes_api, config, minimum):
    _, engine, request = classes_api
    await config.stop()
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE system_config SET config_json=to_jsonb(CAST(:n AS int)) "
                                  "WHERE config_key='auth.password_min_length'"), {"n": minimum})
    await config.start()
    data = b"07821,Student,,"
    response = await send(request, data)
    assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
    secret = response.json()["rows"][0]["initial_password"]
    length = len(secret)
    assert minimum <= length <= 128
    async with engine.connect() as reader:
        row = (await reader.execute(text("SELECT must_change_password, password_hash FROM users "
                                         "WHERE student_no='07821'"))).one()
        verified = verify_password(row.password_hash, secret)
        assert row.must_change_password and verified
        audit = await reader.scalar(text("SELECT payload_json FROM events"))
        assert set(audit) == {"operation", "changed", "student_ids"}
    retry = await send(request, data)
    assert retry.json()["rows"][0]["initial_password"] is None
