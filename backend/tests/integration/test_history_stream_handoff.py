"""D21-A L01–05. Real PG history, ASGI handoff and bounded replay (§3.3.19, §3.7)."""
import asyncio
import json
from contextlib import aclosing, asynccontextmanager

from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_event_history_pg import history as history
from test_events_sse import classes_api as classes_api, lab as lab, subscribe

from cyberlab.api.v1 import events
from cyberlab.common.config import ConfigService
from cyberlab.db.models.events import Event
from cyberlab.events.store import append_event
from cyberlab.main_api import create_app


async def message(tx, key, sid="sa", level="student"):
    data = dict(message_id=key, session_id=sid, role="student", kind="text", hint_level=None)
    return await append_event(tx, Event(event_id=key, event_type="message.created", aggregate_type="message",
                                       aggregate_id=key, session_id=sid, visibility=level, payload_json=data))


@asynccontextmanager
async def channel(app, cursor):
    incoming, sent = asyncio.Queue(1), asyncio.Queue(8)
    ids = () if cursor is None else (str(cursor).encode(),)
    scope = dict(type="http", method="GET", path="/api/v1/events/stream",
                 headers=subscribe("s3", "session", "sa", ids).request.scope["headers"],
                 query_string=b"scope_type=session&scope_id=sa")
    task = asyncio.create_task(app(scope, incoming.get, sent.put))

    async def expect(seq):
        lines = (await asyncio.wait_for(sent.get(), 5))["body"].decode().splitlines()
        assert lines[0] == f"id: {seq}"
        item = json.loads(lines[2].removeprefix("data: "))
        assert (item["session_id"], item["seq"]) == ("sa", seq)

    try:
        assert (await asyncio.wait_for(sent.get(), 5))["status"] == 200
        yield expect
    finally:
        incoming.put_nowait({"type": "http.disconnect"})
        await asyncio.wait_for(task, 5)


async def test_page_to_live(lab, history, migrated_database, monkeypatch):
    engine, _ = lab
    write = async_sessionmaker(engine)
    monkeypatch.setattr(events, "DATABASE_URL", migrated_database.role_urls["cyberlab_api"])
    app = create_app(lambda: ConfigService(events.DATABASE_URL))
    empty = await history("s3", session_id="sa")
    assert empty.status_code == 200 and not empty.json()["items"] and empty.json()["next_cursor"] is None
    async with write.begin() as tx:
        first = await message(tx, "first")
    page = (await history("s3", session_id="sa")).json()
    [item] = page["items"]
    assert page["next_cursor"] is None and item["seq"] == first
    async with write() as tx:
        await tx.begin()
        gap = await message(tx, "gap")
        await tx.rollback()
    async with write.begin() as tx:
        missed = await message(tx, "missed")
        await message(tx, "staff", level="teacher")
        elsewhere = await message(tx, "elsewhere", sid="sb")
    assert first < gap < missed < elsewhere
    no_header = subscribe("s3", "session", "sa", ())
    await no_header.read()
    assert no_header.cursor == elsewhere
    async with app.router.lifespan_context(app), asyncio.timeout(20):
        async with channel(app, 0) as from_empty:
            await from_empty(first)
            await from_empty(missed)
        async with channel(app, item["seq"]) as resume, channel(app, None) as fresh:
            await resume(missed)
            async with write.begin() as tx:
                live = await message(tx, "silent")  # No NOTIFY. Poll both subscriptions.
            await resume(live)
            await fresh(live)
            probe = asyncio.Event()
            app.state.subscribers.add(probe)
            try:
                for _ in range(2):
                    probe.clear()
                    async with asyncio.timeout(4):
                        while not probe.is_set():
                            async with engine.begin() as db:
                                await db.execute(text("SELECT pg_notify('cyberlab_events', :n)"), {"n": str(live)})
                            await asyncio.sleep(0.05)
            finally:
                app.state.subscribers.discard(probe)
            async with write.begin() as tx:
                last = await message(tx, "last")
            await resume(last)
            await fresh(last)
        assert not app.state.subscribers and engine.pool.checkedout() == 0


async def test_visible_boundaries(lab, history):
    async with async_sessionmaker(lab[0]).begin() as tx:
        expected = []
        for n in range(501):
            if n in (0, 99, 499):
                await message(tx, f"hidden{n}", level="teacher")
                await message(tx, f"other{n}", sid="sb")
            expected.append(await message(tx, f"m{n}"))
    first = (await history("s3", session_id="sa", limit=100)).json()
    assert [item["seq"] for item in first["items"]] == expected[:100]
    for pos in (98, 100):
        after = max(99, pos) + 1
        page = await history("s3", session_id="sa", limit=100, cursor=first["next_cursor"], after_seq=expected[pos])
        assert [item["seq"] for item in page.json()["items"]] == expected[after:after + 100]
    stream = subscribe("s3", "session", "sa", (b"0",))
    await stream.read()
    async with aclosing(stream.batches(asyncio.Event())) as batches, asyncio.timeout(5):
        assert [e.seq for e in await anext(batches)] == expected[:500]
        assert [e.seq for e in await anext(batches)] == expected[500:]
