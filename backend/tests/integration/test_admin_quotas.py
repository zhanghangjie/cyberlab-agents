"""US-018 through the real API and a migrated PostgreSQL database."""
import asyncio

import httpx
import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api

from cyberlab.common.db.repositories.users import UsersRepository
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.main_api import create_app

PATH = "/api/v1/admin/quotas"
HEADER = "X-Config-Versions"


@pytest.fixture()
async def settings_api(classes_api):
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test") as client:
        async def send(path=PATH, *, method="GET", actor="a1", versions=None, headers=(), **kwargs):
            token = create_access_token(actor, "admin", 300, DUMMY_PASSWORD_HASH)
            auth = [("Authorization", f"Bearer {token}")]
            if versions is not None:
                auth.append((HEADER, versions))
            return await client.request(method, path, headers=[*auth, *headers], **kwargs)

        yield send


def test_quota_openapi():
    operations = create_app().openapi()["paths"][PATH]
    put = operations["put"]
    assert len(put["requestBody"]["content"]["application/json"]["schema"]["required"]) == 11
    assert any(p["name"] == HEADER and p["required"] for p in put["parameters"])
    for method in ("get", "put"):
        assert HEADER in operations[method]["responses"]["200"]["headers"]


async def test_admin_quota_round_trip(settings_api, classes_api, monkeypatch):
    calls = []
    monkeypatch.setattr(bus, "notify_committed", calls.append)
    before = await settings_api()
    assert before.status_code == 200 and before.headers["cache-control"] == "no-store"
    versions = before.headers[HEADER]
    assert len(versions.split(",")) == 9
    body = before.json() | {"max_host_sandboxes": 22, "cpu_cores": 1.5, "max_active_sessions_per_student": 3}
    saved = await settings_api(method="PUT", versions=versions, json=body)
    assert saved.status_code == 200 and saved.json() == body and saved.headers["cache-control"] == "no-store"
    assert saved.headers[HEADER].count("=2") == 3
    assert (await settings_api()).json() == body
    replay = await settings_api(method="PUT", versions=saved.headers[HEADER], json=body)
    assert replay.status_code == 200 and replay.headers[HEADER] == saved.headers[HEADER]
    async with classes_api[1].connect() as reader:
        events = (await reader.execute(text("SELECT seq, aggregate_id FROM events ORDER BY seq"))).all()
        assert len(calls) == 6 and calls == [row.seq for row in events]
        assert [row.aggregate_id for row in events[::2]] == [
            "quota.max_host_sandboxes", "sandbox.default_limits", "session.max_active_per_student"]


async def test_invalid_quota_update_leaves_config_unchanged(settings_api, classes_api, monkeypatch):
    before = await settings_api()
    versions, body = before.headers[HEADER], before.json()
    calls = []
    monkeypatch.setattr(bus, "notify_committed", calls.append)
    for header in (None, versions + ",unknown=1", versions + "," + versions, versions.split(",")[0],
                   versions.replace("=1", "=01"), versions.replace("=1", "=9007199254740992")):
        assert (await settings_api(method="PUT", versions=header, json=body)).status_code == 400
    for headers in ([(HEADER, versions)], [("Idempotency-Key", "")]):
        assert (await settings_api(method="PUT", versions=versions, headers=headers, json=body)).status_code == 400
    for bad in ({"max_range_per_student": 21}, {"lease_max_seconds": 60}, {"cpu_cores": "1"},
                {"memory_mb": 512.0}, {"pids_limit": True}, {"max_code_exec_per_student": 0}):
        response = await settings_api(method="PUT", versions=versions, json=body | {"cpu_cores": 2} | bad)
        assert response.status_code == 422 and response.json()["error"]["code"] == "INVALID_CONFIG_VALUE"
    assert (await settings_api()).json() == body and calls == []
    async with classes_api[1].connect() as reader:
        assert await reader.scalar(text("SELECT count(*) FROM events")) == 0


async def test_non_admin_cannot_update_quotas(settings_api):
    for actor in ("s1", "t1"):
        assert (await settings_api(actor=actor)).status_code == 403
        assert (await settings_api(method="PUT", actor=actor, json={})).status_code == 403


async def test_quota_serializes_conflicting_batches(settings_api, monkeypatch):
    before = await settings_api()
    calls = []
    monkeypatch.setattr(bus, "notify_committed", calls.append)
    results = await asyncio.wait_for(asyncio.gather(*(
        settings_api(method="PUT", versions=before.headers[HEADER], json=before.json() | {"cpu_cores": n})
        for n in (2, 3))), timeout=10)
    assert sorted(r.status_code for r in results) == [200, 409]
    assert (await settings_api()).json() == next(r.json() for r in results if r.status_code == 200)
    assert len(calls) == 2


async def test_quota_rechecks_admin_after_lock(settings_api, classes_api, monkeypatch):
    before = await settings_api()
    pending = asyncio.Event()
    lock = UsersRepository.lock_users

    async def observe(self, *ids):
        pending.set()
        return await lock(self, *ids)

    monkeypatch.setattr(UsersRepository, "lock_users", observe)
    async with classes_api[1].begin() as writer:
        await writer.execute(text("UPDATE users SET role='teacher' WHERE user_id='a1'"))
        task = asyncio.create_task(settings_api(method="PUT", versions=before.headers[HEADER],
                                                json=before.json() | {"cpu_cores": 2}))
        await asyncio.wait_for(pending.wait(), 5)
    assert (await asyncio.wait_for(task, 5)).status_code == 403
    async with classes_api[1].connect() as reader:
        assert await reader.scalar(text("SELECT count(*) FROM events")) == 0
        assert await reader.scalar(text("SELECT count(*) FROM system_config WHERE updated_by IS NOT NULL")) == 0
