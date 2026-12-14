"""US-018 / R-044: common versions across the configuration and quota APIs."""
import asyncio

import httpx
import pytest
from sqlalchemy import text
from test_admin_quotas import HEADER, settings_api as settings_api
from test_classes import classes_api as classes_api

from cyberlab.common.config import CONFIG_SPEC
from cyberlab.domain.auth.jwt import create_access_token
from cyberlab.domain.auth.password import DUMMY_PASSWORD_HASH
from cyberlab.events import bus
from cyberlab.main_api import create_app

BASE = "/api/v1/admin/system-config"
HOST = BASE + "/quota.max_host_sandboxes"
RANGE = BASE + "/quota.max_range_per_student"
RATIO = BASE + "/llm.soft_threshold_ratio"


@pytest.fixture(autouse=True)
def notices(monkeypatch):
    calls = []
    monkeypatch.setattr(bus, "notify_committed", calls.append)
    return calls


def test_config_openapi():
    paths = create_app().openapi()["paths"]
    for suffix, method in (("", "get"), ("/{config_key}/history", "get"),
                           ("/{config_key}", "put"), ("/{config_key}/restore", "post")):
        spec = paths[BASE + suffix][method]
        assert HEADER in spec["responses"]["200"]["headers"]
        if method != "get":
            assert spec["requestBody"]["required"]
            assert any(p["name"] == HEADER and p["required"] for p in spec["parameters"])


async def test_config_auth_before_existence(settings_api):
    for suffix, method in (("", "GET"), ("/unknown/history", "GET"),
                           ("/unknown", "PUT"), ("/unknown/restore", "POST")):
        for actor in ("s1", "t1"):
            assert (await settings_api(BASE + suffix, method=method, actor=actor)).status_code == 403
    assert (await settings_api(BASE + "/unknown/history")).status_code == 404


async def test_invalid_config_value_leaves_no_row_change_or_event(settings_api, classes_api, notices):
    before = await settings_api(BASE)
    versions = before.headers[HEADER]
    assert [item["config_key"] for item in before.json()] == sorted(CONFIG_SPEC)
    assert len(versions.split(",")) == 41 and before.headers["cache-control"] == "no-store"
    for data, status in [('{"config_json":22,"config_json":23}', 400), ('{"extra":1}', 400),
                         ('{"config_json":null}', 422), ('{"config_json":false}', 422),
                         ('{"config_json":0}', 422), ('{"config_json":{"v":1,"v":2}}', 422)]:
        failed = await settings_api(HOST, method="PUT", versions=versions, content=data)
        assert failed.status_code == status
    for path, method, field in ((HOST, "PUT", "config_json"), (HOST + "/restore", "POST", "version")):
        raw = '{"' + field + '":{"v":1,"v":2}}'
        failed = await settings_api(path, method=method, versions=versions, content=raw,
                                    headers=[("Idempotency-Key", "private-value")])
        assert failed.status_code == 400 and "private-value" not in failed.text
    for version in (None, True, 0, 1.5, 2**53):
        failed = await settings_api(HOST + "/restore", method="POST", versions=versions, json={"version": version})
        assert failed.status_code == 400
    missing = await settings_api(HOST + "/restore", method="POST", versions=versions, json={"version": 1})
    assert missing.status_code == 404
    assert (await settings_api(BASE)).json() == before.json() and not notices
    async with classes_api[1].connect() as conn:
        assert await conn.scalar(text("SELECT count(*) FROM events")) == 0


async def test_bidirectional_version_conflicts(settings_api, notices):
    quota = await settings_api()
    versions = (await settings_api(BASE)).headers[HEADER]
    key = "quota.max_host_sandboxes"
    updated = await settings_api(HOST, method="PUT", versions=versions, json={"config_json": 25})
    assert updated.status_code == 200 and updated.json()["effect_scope"] == "next_renew"
    assert len(updated.headers[HEADER].split(",")) == 3 and f"{key}=2" in updated.headers[HEADER]
    stale = await settings_api(method="PUT", versions=quota.headers[HEADER], json=quota.json())
    assert stale.status_code == 409
    fresh = await settings_api()
    changed = fresh.json() | {"max_range_per_student": 21}
    assert (await settings_api(method="PUT", versions=fresh.headers[HEADER], json=changed)).status_code == 200
    # HOST itself has not changed, but the related student limit has.
    for path, method, data in ((HOST, "PUT", {"config_json": 29}), (HOST + "/restore", "POST", {"version": 1})):
        conflict = await settings_api(path, method=method, versions=updated.headers[HEADER], json=data)
        assert conflict.status_code == 409
    history = await settings_api(HOST + "/history")
    assert history.json() == [1]
    # Restoring the initial host limit of 20 would violate the current student limit of 21.
    denied = await settings_api(HOST + "/restore", method="POST", versions=history.headers[HEADER], json={"version": 1})
    assert denied.status_code == 422 and len(notices) == 4
    assert (await settings_api()).json() == changed


async def test_concurrent_related_settings_have_one_winner(settings_api, notices):
    versions = (await settings_api(BASE)).headers[HEADER]
    results = await asyncio.wait_for(asyncio.gather(
        settings_api(HOST, method="PUT", versions=versions, json={"config_json": 2}),
        settings_api(RANGE, method="PUT", versions=versions, json={"config_json": 3})), 10)
    assert sorted(r.status_code for r in results) == [200, 409] and len(notices) == 2
    current = (await settings_api()).json()
    assert current["max_range_per_student"] <= current["max_host_sandboxes"]


async def test_restore_after_service_restart(settings_api, classes_api, notices):
    versions = (await settings_api(BASE)).headers[HEADER]
    exact = "0.812345678901234567890123456789012345"
    updated = await settings_api(RATIO, method="PUT", versions=versions, content='{"config_json":' + exact + '}')
    assert updated.status_code == 200 and '"config_json":' + exact in updated.text
    changed = await settings_api(RATIO, method="PUT", versions=updated.headers[HEADER], json={"config_json": 0.6})
    assert changed.status_code == 200
    # Drop the pool and use a fresh ASGI app; no in-memory state from the writer is needed.
    await classes_api[1].dispose()
    token = create_access_token("a1", "admin", 300, DUMMY_PASSWORD_HASH)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app()), base_url="http://test",
                                 headers={"Authorization": f"Bearer {token}"}) as client:
        for version in (3, 4):
            history = await client.get(RATIO + "/history")
            assert history.json() == list(range(version - 1, 0, -1))
            restored = await client.post(RATIO + "/restore", headers={HEADER: history.headers[HEADER]},
                                         json={"version": 2})
            assert restored.status_code == 200 and '"config_json":' + exact in restored.text
            assert restored.headers[HEADER] == f"llm.soft_threshold_ratio={version + 1}"
            assert restored.headers["cache-control"] == "no-store"
    async with classes_api[1].connect() as conn:
        records = (await conn.execute(text("SELECT seq, visibility, payload_json FROM events ORDER BY seq"))).all()
        assert [event.seq for event in records] == notices and len(notices) == 8
        assert all(event.visibility == "admin" for event in records)
        assert [r.payload_json["restored_from"] for r in records[::2]] == [None, None, 2, 2]
