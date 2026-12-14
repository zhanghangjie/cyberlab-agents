"""R-044: revision chains, exact numbers, locked identity and rollback."""
from decimal import Decimal

import pytest
from fastapi import BackgroundTasks, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from test_classes import classes_api as classes_api

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.admin_users import require_admin
from cyberlab.common.config import CONFIG_SPEC, admin
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH


async def change(db, tasks, key, value, version=1):
    token = create_access_token("a1", "teacher", 300, DUMMY_PASSWORD_HASH)
    request = Request({"type": "http", "method": "PUT", "path": "/api/v1/admin/system-config/" + key,
                       "headers": [(b"authorization", f"Bearer {token}".encode()),
                                   (b"x-config-versions", f"{key}={version}".encode())]})
    actor = await require_admin(await deps.get_current_user(request, await deps._bearer(request), db))
    return await admin.write(db, request, actor, tasks, {key: value})


async def test_seed_and_decimal_history(classes_api):
    engine = classes_api[1]
    key = "llm.soft_threshold_ratio"
    exact = Decimal("0.87654321098765432109876543210987654321")
    async with AsyncSession(engine) as db, db.begin():
        rows = await admin.read(db, set(CONFIG_SPEC))
        assert len(rows) == 41 and {row.version for row in rows.values()} == {1}
        tasks = BackgroundTasks()
        result = await change(db, tasks, key, exact)
        assert result[key].value == exact and len(tasks.tasks) == 2
        assert (await change(db, tasks, key, exact, 2))[key].version == 2
        assert len(tasks.tasks) == 2
    async with AsyncSession(engine) as db, db.begin():
        updated = await change(db, BackgroundTasks(), key, Decimal("0.7"), 2)
        assert updated[key].history == [Decimal("0.8"), exact]
    async with AsyncSession(engine) as reader:
        persisted = await admin.read(reader, {key})
        assert persisted[key].version == 3 and persisted[key].history[-1] == exact


async def test_audit_failure_rolls_back_without_notification(classes_api, monkeypatch):
    engine = classes_api[1]
    tasks = BackgroundTasks()
    append = admin.append_event

    async def reject_second(db, event):
        if event.event_type == "system.config_updated":
            raise RuntimeError("audit unavailable")
        return await append(db, event)

    monkeypatch.setattr(admin, "append_event", reject_second)
    with pytest.raises(RuntimeError, match="audit unavailable"):
        async with AsyncSession(engine) as db, db.begin():
            await change(db, tasks, "elo.k_factor", 48)
    assert not tasks.tasks
    async with AsyncSession(engine) as reader:
        assert await reader.scalar(text("SELECT count(*) FROM events")) == 0
        assert (await admin.read(reader, {"elo.k_factor"}))["elo.k_factor"].value == 32


@pytest.mark.parametrize("tamper", [
    "UPDATE system_config SET config_json='33' WHERE config_key='elo.k_factor'",
    """INSERT INTO events(event_id,event_type,aggregate_type,aggregate_id,visibility,actor_id,payload_json)
       VALUES ('orphan','system.config_revision','system_config','elo.k_factor','admin','a1',
               '{"version": 1,"previous": 32,"restored_from": null}')""",
])
async def test_untrusted_history_cannot_be_overwritten(classes_api, tamper):
    engine = classes_api[1]
    async with engine.begin() as writer:
        await writer.execute(text(tamper))
    tasks = BackgroundTasks()
    with pytest.raises(PlatformError) as error:
        async with AsyncSession(engine) as db, db.begin():
            await change(db, tasks, "elo.k_factor", 44)
    assert error.value.status_code == 409 and not tasks.tasks
