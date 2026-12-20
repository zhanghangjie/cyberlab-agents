"""D21-C L10–12. Synthetic rows in the disposable fixture only, under the §2.5 writer lock."""
from sqlalchemy import insert
from test_event_history_pg import history as history, page
from test_events_sse import classes_api as classes_api, lab as lab
from test_history_stream_handoff import channel

from cyberlab.api.v1 import events
from cyberlab.common.config import ConfigService
from cyberlab.db.models.events import Event
from cyberlab.events.store import _LOCK_EVENTS
from cyberlab.main_api import create_app


async def seed_high(db, seq, **changes):
    key = f"e{seq}"
    payload = dict(message_id=key, session_id="sa", role="student", kind="text", hint_level=None)
    await db.execute(_LOCK_EVENTS)
    await db.execute(insert(Event.__table__).inline().values(
        seq=seq, event_id=key, event_type="message.created", aggregate_type="message",
        aggregate_id=key, session_id="sa", visibility="student", payload_json=payload | changes))


async def test_exact_high_seq_handoff(lab, history, migrated_database, monkeypatch):
    edge, top = 2**53, 2**63 - 1
    async with lab[0].begin() as db:
        await seed_high(db, edge)
    tail = await history("s3", session_id="sa", after_seq=edge - 1)
    assert page(tail, f"e{edge}") is None and tail.json()["items"][0]["seq"] == edge
    async with lab[0].begin() as db:
        await seed_high(db, edge + 1)
        await seed_high(db, top)
    monkeypatch.setattr(events, "DATABASE_URL", migrated_database.role_urls["cyberlab_api"])
    app = create_app(lambda: ConfigService(events.DATABASE_URL))
    async with app.router.lifespan_context(app), channel(app, tail.json()["items"][0]["seq"]) as expect:
        await expect(edge + 1)
        await expect(top)
    assert not app.state.subscribers and lab[0].pool.checkedout() == 0
    final = await history("s3", session_id="sa", after_seq=top - 1)
    assert page(final, f"e{top}") is None and final.json()["items"][0]["seq"] == top
    assert page(await history("s3", session_id="sa", after_seq=top)) is None


async def test_invalid_and_future_positions(lab, history):
    import asyncio
    from contextlib import aclosing

    import httpx
    from test_events_sse import subscribe
    from test_report_generate import rejected

    top = 2**63 - 1
    async with lab[0].begin() as db:
        await seed_high(db, top - 3)
        await seed_high(db, top - 2)
    cursor = page(await history("s3", session_id="sa", limit=1), f"e{top - 3}")
    assert cursor
    for field, value in (("cursor", cursor + "!"), ("after_seq", top + 1)):
        reply = await history("s3", session_id="sa", **{field: value})
        assert reply.status_code == 400 and reply.json()["error"]["code"] == "VALIDATION_ERROR"
        assert str(value) not in reply.text
    path = "/api/v1/events/stream?scope_type=session&scope_id=sa"
    transport = httpx.ASGITransport(app=create_app())
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client, asyncio.timeout(6):
        for ids in [(cursor.encode(),), (b"0", b"0"), (str(top + 1).encode(),)]:
            headers = subscribe("s3", "session", "sa", ids).request.scope["headers"]
            rejected(await client.get(path, headers=headers), 400, "INVALID_LAST_EVENT_ID")

    stream = subscribe("s3", "session", "sa", (str(top).encode(),))
    await stream.read()
    assert stream.cursor == top
    async with lab[0].begin() as db:
        await seed_high(db, top)
    assert page(await history("s3", session_id="sa", after_seq=top - 2), f"e{top}") is None
    ticks = iter([0, 0, 15, 15, 15, 1800])
    wake = asyncio.Event()
    async with aclosing(stream.batches(wake, ticks.__next__)) as batches, asyncio.timeout(4):
        assert await anext(batches) == [] and stream.cursor == top
        wake.set()
        assert await anext(batches, None) is None


async def test_bad_page_never_yields_a_resume_point(lab, history):
    from test_report_generate import PROBE, rejected

    async with lab[0].begin() as db:
        await seed_high(db, 100, extension=PROBE)
        await seed_high(db, 101, message_id=PROBE)
        await seed_high(db, 102)
    safe = await history("s3", session_id="sa", limit=1)
    cursor = page(safe, "e100")
    assert cursor and "extension" not in safe.json()["items"][0]["payload_json"]
    for params in (dict(cursor=cursor), dict(after_seq=100), {}):
        response = await history("s3", session_id="sa", **params)
        rejected(response, 500, "INTERNAL_ERROR")
        assert set(response.json()) == {"error"}
