"""Real, authenticated synthetic dataset reads (US-010, R-051)."""
import hashlib
import json
from base64 import urlsafe_b64decode, urlsafe_b64encode

import pytest
from sqlalchemy import text
from test_classes import classes_api as classes_api
from test_log_session_start import START, counts, log_api as log_api
from test_session_list import create


def dataset(session):
    return f"{START}/{session['session_id']}/log-analysis/dataset"


async def test_log_pages_reproduce_original_asset(log_api):
    send, engine, (a, _) = log_api
    path = dataset(await create(send, a))
    before = await counts(engine)
    data = (await send("GET", path)).json()
    assert set(data) == {"fields", "dataset_id", "randomization_seed", "variant", "entries", "next_cursor"}
    assert data["dataset_id"] == "ds_demo" and data["next_cursor"] is None
    assert data["fields"] == ["ts", "source_ip", "method", "path", "status", "ua", "bytes"]
    rows = data["entries"]
    assert len(rows) == 8 and all(list(row) == data["fields"] for row in rows)
    assert [r["ts"] for r in rows] == sorted(r["ts"] for r in rows)
    assert [r["source_ip"] for r in rows if r["path"] == "/courses"] == ["192.0.2.15", "192.0.2.16", "192.0.2.15"]
    hashes = [int(hashlib.sha256(f"v1:{data['randomization_seed']}:{i}".encode()).hexdigest(), 16)
              for i in range(3)]
    assert data["variant"] == "AB"[hashes[0] % 2]
    assert [r["bytes"] for r in rows if r["path"] in ("/news", "/map")] == [
        (750, 300)[h % 2] + (h // 2) % 1024 for h in sorted(hashes[1:], key=lambda h: h % 2)]
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET version=2, status='retired', spec_json='{}' WHERE scenario_id='logs'"))
    first = (await send("GET", path, "t1", params={"limit": 3})).json()
    last = (await send("GET", path, "a1", params={"cursor": first["next_cursor"], "limit": 500})).json()
    assert first["entries"] + last["entries"] == rows and last["next_cursor"] is None
    assert (await send("GET", path)).json() == data
    assert await counts(engine) == before


async def test_log_cursor_scope_and_reauthorization(log_api):
    send, engine, (a, _) = log_api
    path = dataset(await create(send, a))
    other = dataset(await create(send, a, "s2"))
    cursor = (await send("GET", path, params={"limit": 1})).json()["next_cursor"]
    assert (await send("GET", path, None)).status_code == 401
    for actor in ("s2", "t2"):
        for url in (path, dataset({"session_id": "missing"})):
            assert (await send("GET", url, actor)).status_code == 403
    assert (await send("GET", dataset({"session_id": "missing"}), "a1")).status_code == 404
    assert (await send("GET", other, "s2", params={"cursor": cursor})).status_code == 400
    for limit in (0, 501):
        assert (await send("GET", path, params={"limit": limit})).status_code == 400
    for pos, bad in [(0, "v2"), (2, "foreign"), (3, True), (4, "ds_new"), (5, "C"),
                     (6, 0), (6, 8), (6, True), (6, 1.0)]:
        fields = json.loads(urlsafe_b64decode(cursor))
        fields[pos] = bad
        forged = urlsafe_b64encode(json.dumps(fields, separators=(",", ":")).encode()).decode()
        assert (await send("GET", path, params={"cursor": forged})).status_code == 400
    async with engine.begin() as db:
        await db.execute(text("UPDATE classes SET teacher_id='t2', status='archived' WHERE class_id='a'"))
        await db.execute(text("UPDATE class_members SET status='removed' WHERE student_id='s1'"))
    for actor, status in (("t1", 403), ("t2", 200), ("s1", 200)):
        assert (await send("GET", path, actor, params={"cursor": cursor})).status_code == status
    async with engine.begin() as db:
        await db.execute(text("UPDATE assignments SET class_id='b' WHERE assignment_id=:a"), {"a": a})
    assert (await send("GET", path)).status_code == 403


@pytest.mark.parametrize("change", [
    "UPDATE sessions SET scenario_version=2",
    "UPDATE sim_runs SET seed='different'",
    "UPDATE sim_runs SET state_json=jsonb_set(state_json, '{dataset_id}', to_jsonb('missing'::text))",
    "UPDATE sim_runs SET status='submitted'",
    "INSERT INTO sim_runs SELECT 'dup',session_id,scenario_id,seed,state_json,status,started_at,ended_at FROM sim_runs",
    "DELETE FROM sim_runs",
])
async def test_corrupt_log_unavailable(log_api, change):
    send, engine, (a, _) = log_api
    path = dataset(await create(send, a))
    async with engine.begin() as db:
        await db.execute(text(change))
    before = await counts(engine)
    response = await send("GET", path)
    assert response.status_code == 503 and response.json()["error"]["code"] == "SCENARIO_UNAVAILABLE"
    assert "ds_demo" not in response.text and "different" not in response.text
    assert await counts(engine) == before


async def test_wrong_kind_only_after_authorization(log_api):
    send, engine, (a, _) = log_api
    path = dataset(await create(send, a))
    async with engine.begin() as db:
        await db.execute(text("UPDATE scenarios SET kind='web_attack', image_ref='demo' WHERE scenario_id='logs'"))
    assert (await send("GET", path, "s2")).status_code == 403
    response = await send("GET", path)
    assert response.status_code == 422 and response.json()["error"]["code"] == "SCENARIO_KIND_MISMATCH"


async def test_damaged_internal_asset_fails_closed(log_api, monkeypatch):
    from cyberlab.domain import log_analysis

    send, _, (a, _) = log_api
    path = dataset(await create(send, a))
    key = ("logs", 1, "ds_demo")
    asset = log_analysis.asset_for(key)
    row = asset.templates[0]
    for damaged in (asset._replace(fixed=None), asset._replace(noise_ratio="bad"),
                    asset._replace(templates=(row._replace(ts=row.ts.replace(tzinfo=None)),)),
                    asset._replace(templates=(row._replace(bytes=None),))):
        monkeypatch.setattr(log_analysis, "_ASSETS", {key: damaged})
        response = await send("GET", path)
        assert response.status_code == 503 and response.json()["error"]["code"] == "SCENARIO_UNAVAILABLE"


async def test_stored_timeline_requires_iso_with_offset(log_api):
    send, engine, (a, _) = log_api
    path = dataset(await create(send, a))
    entry = dict(source_ip="192.0.2.12", event_type="library", description="Campus library")
    items = dict(timeline=[entry], suspicious_sources=[], remediation=[], notes=None)
    sub = dict(submission_id="sub_" + "0" * 26, client_seq=1, version=1, items=items)
    now = "2026-03-01T01:01:00Z"
    for value, expected in [(now, 200), (0, 503), ("2026-03-01T01:01:00", 503), (now[:-1] + "+01:70", 503)]:
        entry["occurred_at"] = value
        async with engine.begin() as db:
            await db.execute(text("""
                UPDATE sim_runs SET status='submitted', state_json=state_json || CAST(:patch AS jsonb)
            """), {"patch": json.dumps(dict(submitted_at=now, submission=sub))})
        response = await send("GET", path)
        assert response.status_code == expected
        assert "Campus library" not in response.text
        if expected == 503:
            assert response.json()["error"]["code"] == "SCENARIO_UNAVAILABLE"
