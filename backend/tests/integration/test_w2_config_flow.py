"""W2 E01 configuration flows through real API reads and independently committed data."""
import asyncio
from datetime import timedelta

import asyncpg

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_admin_quotas import HEADER, settings_api as settings_api
from test_classes import classes_api as classes_api
from test_config_listen import _wait_for
from test_events_sse import lab as lab
from test_weights import BODY, CLASS, GLOBAL, OTHER, VALUES, weights as weights

from cyberlab.common import config
from cyberlab.events import bus


async def test_scheduled_class_weights_preserve_existing_snapshot(lab, weights):
    engine, _ = lab

    async def read_class():
        response = await weights(CLASS, "t1", None)
        assert response.status_code == 200
        return response.json()

    global_row = await weights(GLOBAL)
    assert global_row.status_code == 200 and global_row.json()["scope"] == "global"
    assert await read_class() == global_row.json()
    override = await weights(CLASS, "t1", BODY | {"config_json": OTHER})
    assert override.status_code == 200 and override.json()["scope"] == "class"
    assert await read_class() == override.json()
    original = override.json()["weight_config_id"]
    async with engine.begin() as writer:
        # Fixture only. Evaluation creation by the consumer belongs to a later wave.
        await writer.execute(text("""
            INSERT INTO evaluations (evaluation_id, session_id, student_id, status, weight_config_id, weights_snapshot)
            SELECT 'ev', 'sa', 's3', 'auto_draft', weight_config_id, config_json
            FROM weight_configs WHERE weight_config_id=:id
        """), {"id": original})
    async with engine.connect() as clock:
        due = await clock.scalar(select(func.statement_timestamp())) + timedelta(seconds=3)
        scheduled = await weights(CLASS, "t1", BODY | {"effective_from": due.isoformat()})
        assert scheduled.status_code == 200 and scheduled.json()["is_active"] is False
        assert await read_class() == override.json()
        await clock.execute(text("SELECT pg_sleep_until(:due)"), {"due": due})
    active = await read_class()
    assert active == scheduled.json() | {"is_active": True}
    assert active["config_json"] == VALUES and active["version"] == 2
    assert (await weights(GLOBAL, body=None)).json() == global_row.json()
    async with engine.connect() as reader:
        snapshot = await reader.execute(text("SELECT weight_config_id, weights_snapshot FROM evaluations WHERE evaluation_id='ev'"))
        assert snapshot.one() == (original, OTHER)


async def test_config_update_reloads_listener(settings_api, classes_api, migrated_database, monkeypatch):
    """Use the real post-commit notification channel, not the polling fallback."""
    service = config.ConfigService(migrated_database.role_urls["cyberlab_api"])
    monkeypatch.setattr(config, "_POLL_SECONDS", 60)
    monkeypatch.setattr(bus, "SessionFactory", async_sessionmaker(classes_api[1]))
    notifications = asyncio.Queue()
    observer = await asyncpg.connect(**migrated_database.role_connect_kwargs["cyberlab_api"])
    notify = bus.notify_committed

    async def after_commit(seq):
        assert await observer.fetchval("SELECT EXISTS(SELECT 1 FROM events WHERE seq=$1)", seq)
        return await notify(seq)

    async def verify(key, value):
        records = await observer.fetch(
            "SELECT seq,event_type,actor_id,visibility FROM events WHERE aggregate_id=$1 ORDER BY seq", key)
        assert [row["event_type"] for row in records] == ["system.config_revision", "system.config_updated"]
        assert all(row["actor_id"] == "a1" and row["visibility"] == "admin" for row in records)
        async with asyncio.timeout(6):
            assert [await notifications.get() for _ in records] == [str(row["seq"]) for row in records]
        await _wait_for(lambda: service._cursor == records[-1]["seq"])
        assert service.get_int(key) == value
        assert await observer.fetchval("SELECT config_json FROM system_config WHERE config_key=$1", key) == str(value)

    try:
        await observer.add_listener("cyberlab_events", lambda *args: notifications.put_nowait(args[-1]))
        monkeypatch.setattr(bus, "notify_committed", after_commit)
        await service.start()
        quota = await settings_api()
        assert service.get_int("quota.max_host_sandboxes") == quota.json()["max_host_sandboxes"] == 20
        saved = await settings_api(method="PUT", versions=quota.headers[HEADER],
                                   json=quota.json() | {"max_host_sandboxes": 26})
        assert saved.status_code == 200
        await verify("quota.max_host_sandboxes", 26)
        assert (await settings_api()).json()["max_host_sandboxes"] == 26

        base = "/api/v1/admin/system-config"
        current = await settings_api(base)
        assert service.get_int("elo.k_factor") == 32
        changed = await settings_api(base + "/elo.k_factor", method="PUT", versions=current.headers[HEADER],
                                     json={"config_json": 48})
        assert changed.status_code == 200 and changed.json()["effect_scope"] == "immediate"
        await verify("elo.k_factor", 48)
        assert service.get_int("quota.max_host_sandboxes") == 26 and notifications.empty()
    finally:
        await asyncio.gather(observer.close(), service.stop())
