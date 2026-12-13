"""Weight selection with migrated PostgreSQL and the API role."""
import asyncio
from datetime import timedelta

import httpx
import pytest
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_classes import classes_api as classes_api  # noqa: PLC0414

from cyberlab.api.schemas.weights import WeightConfigView
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.weight_configs import WeightConfigsRepository
from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.db.models.weight_configs import WeightConfig
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.main_api import create_app

VALUES = dict(practical=0.4, innovation=0.3, teamwork=0.1, literacy=0.2)
OTHER = dict(practical=0.3, innovation=0.4, teamwork=0.1, literacy=0.2)


async def test_class_weight_precedes_global(classes_api):
    _, engine, _ = classes_api
    async with async_sessionmaker(engine).begin() as db:
        repo = WeightConfigsRepository(db)
        seed = await repo.current("a")
        assert seed.scope == "global" and seed.version == 1
        assert await ClassesRepository(db).get("t1", "teacher", "a", for_update=True)
        first, created, wins = await repo.save_locked("a", "t1", seed.config_json, None)
        assert created and wins and first.version == 1
        assert await repo.save_locked("a", "t1", seed.config_json, None) == (first, False, True)
        assert await repo.current("b") is seed
        assert await repo.current("a") is first
        assert WeightConfigView.model_validate(first).created_at >= seed.created_at


async def test_future_weight_activation(classes_api):
    _, engine, _ = classes_api
    sessions = async_sessionmaker(engine)
    async with sessions.begin() as db:
        repo = WeightConfigsRepository(db)
        assert await repo.lock_global()
        now = await db.scalar(select(func.statement_timestamp()))
        future = now + timedelta(seconds=1)
        scheduled, created, wins = await repo.save_locked(None, "a1", VALUES, future)
        assert created and not wins
        assert (await repo.current(None)).version == 1
        assert await repo.save_locked(None, "a1", VALUES, future) == (scheduled, False, False)
        for values in (VALUES, OTHER):
            row, created, wins = await repo.save_locked(None, "a1", values, now)
            assert created and wins
        assert (await repo.current(None)).version == 4
    async with sessions.begin() as db:
        history = list(await db.scalars(select(WeightConfig).order_by(WeightConfig.version)))
        assert [r.is_active for r in history] == [False, False, False, True]
        assert history[1].config_json == VALUES and history[1].effective_from == future
        await db.scalar(select(func.pg_sleep(1)))
        repo = WeightConfigsRepository(db)
        assert await repo.current(None) is history[1]
        assert await repo.lock_global()
        immediate, created, wins = await repo.save_locked(None, "a1", VALUES, None)
        assert created and wins and immediate.version == 5


async def test_concurrent_global_versions(classes_api):
    _, engine, _ = classes_api
    sessions = async_sessionmaker(engine)

    async def write(values):
        async with sessions.begin() as db:
            repo = WeightConfigsRepository(db)
            assert await repo.lock_global()
            row, created, wins = await repo.save_locked(None, "a1", values, None)
            assert created and wins
            return row.version

    assert sorted(await asyncio.gather(write(VALUES), write(OTHER))) == [2, 3]
    async with sessions.begin() as db:
        assert (await WeightConfigsRepository(db).current(None)).version == 3


GLOBAL = "/admin/weights/global"
CLASS = "/classes/a/weights"
BODY = {"config_json": VALUES, "effective_from": None}


@pytest.fixture()
async def weights(classes_api):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        async def send(path=GLOBAL, actor="a1", body=BODY, *, headers=()):
            token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
            return await client.request("GET" if body is None else "PUT", "/api/v1" + path, json=body,
                                        headers=[("Authorization", f"Bearer {token}"), *headers])

        yield send


async def assert_unchanged(engine):
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0
        assert (await conn.execute(text("SELECT version, is_active FROM weight_configs"))).one() == (1, True)


async def test_weight_sum_invalid(weights, classes_api):
    for invalid in (0.3999, -1, 1.1, 0.40001):
        response = await weights(body=BODY | {"config_json": VALUES | {"practical": invalid}})
        assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_CONFIG_VALUE"
    precise = VALUES | {"practical": 0.40001, "innovation": 0.29999}
    assert (await weights(CLASS, body=BODY | {"config_json": precise})).status_code == 422
    for invalid in (True, "0.4", None):
        assert (await weights(body=BODY | {"config_json": VALUES | {"practical": invalid}})).status_code == 400
    for date in ("2030-01-01X12:00:00Z", "2030-01-01T12:00:00", "2030-01-01T12:00:00+02:60", 123):
        assert (await weights(body=BODY | {"effective_from": date})).status_code == 400
    for body in ({"config_json": VALUES}, BODY | {"extra": True}, BODY | {"config_json": VALUES | {"x": 0}}):
        assert (await weights(body=body)).status_code == 400
    await assert_unchanged(classes_api[1])


async def test_weight_permissions(weights, classes_api):
    for body in (None, BODY):
        for path, actor in ((CLASS, "s1"), (CLASS, "t2"), (GLOBAL, "t1"), ("/classes/missing/weights", "t1")):
            assert (await weights(path, actor, body)).status_code == 403
        assert (await weights("/classes/missing/weights", body=body)).status_code == 404
    archived = "/classes/b/weights"
    assert (await weights(archived, "t2", None)).status_code == 200
    assert (await weights(archived, "t2")).status_code == 409
    for path in (GLOBAL, CLASS, archived):
        assert (await weights(path, headers=[("Idempotency-Key", "")])).status_code == 400
    await assert_unchanged(classes_api[1])


async def test_weight_audit_rollback(weights, classes_api, monkeypatch):
    calls = []

    async def reject(*_):
        raise RuntimeError("audit unavailable")

    monkeypatch.setattr(bus, "notify_committed", calls.append)
    monkeypatch.setattr("cyberlab.api.v1.classes.append_event", reject)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        await weights()
    assert calls == []
    await assert_unchanged(classes_api[1])


async def test_weights_post_commit_and_replay(weights, classes_api, monkeypatch):
    engine = classes_api[1]
    seen = []

    async def notify(seq):
        async with engine.connect() as conn:
            seen.append((await conn.execute(text("SELECT * FROM events WHERE seq=:n"), {"n": seq})).one())

    monkeypatch.setattr(bus, "notify_committed", notify)
    scheduled = BODY | {"effective_from": "2099-01-01T01:00:00+01:00"}
    response = await weights(body=scheduled)
    assert response.status_code == 200 and response.json()["is_active"] is False
    assert (await weights(body=BODY | {"effective_from": "2099-01-01T00:00:00Z"})).json() == response.json()
    current = (await weights(body=None)).json()
    assert current["version"] == 1 and current["is_active"] is True
    first = (await weights(CLASS, "t1")).json()
    assert first["version"] == 1 and first == (await weights(CLASS, "t1", None)).json()
    updated = (await weights(CLASS, body=BODY | {"config_json": OTHER})).json()
    assert updated["is_active"] is True and updated["version"] == 2
    assert len(seen) == 2
    for event, data in zip(seen, [response.json(), updated], strict=True):
        assert (event.actor_id, event.visibility, event.session_id) == ("a1", "admin", None)
        assert (event.aggregate_type, event.aggregate_id) == ("weight_config", data["weight_config_id"])
        assert event.event_type == "weight.admin_mutation"
        assert event.payload_json == {"scope": data["scope"], "version": 2}
    async with engine.connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 2
        assert await conn.scalar(text("SELECT created_by FROM weight_configs WHERE class_id='a' AND version=1")) == "t1"


@pytest.mark.parametrize("path", [GLOBAL, CLASS])
async def test_weight_lock_rechecks_admin(path, weights, classes_api, monkeypatch):
    engine = classes_api[1]
    pending = asyncio.Event()
    lock = UsersRepository.lock_users

    async def observe(self, *ids):
        pending.set()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", observe)
    async with engine.begin() as writer:
        await writer.execute(text("UPDATE users SET role='teacher' WHERE user_id='a1'"))
        task = asyncio.create_task(weights(path))
        await asyncio.wait_for(pending.wait(), 5)
    assert (await asyncio.wait_for(task, 5)).status_code == 403
    await assert_unchanged(engine)


async def test_concurrent_first_class_weights(weights, classes_api):
    writes = weights(CLASS, "t1"), weights(CLASS, "a1", BODY | {"config_json": OTHER})
    responses = await asyncio.wait_for(asyncio.gather(*writes), timeout=5)
    assert all(response.status_code == 200 for response in responses)
    assert sorted(response.json()["version"] for response in responses) == [1, 2]
    async with classes_api[1].connect() as conn:
        query = text("SELECT version, is_active FROM weight_configs WHERE class_id='a' ORDER BY version")
        assert (await conn.execute(query)).all() == [(1, False), (2, True)]
