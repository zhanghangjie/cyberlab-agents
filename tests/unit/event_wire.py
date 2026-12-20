"""R-132 §3.7. Real serializers fed synthetic rows only. No authorization or DB evidence."""
import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from fastapi import Request

from cyberlab.api.v1.events import Subscription, event_history, stream
from cyberlab.db.models.events import Event
from cyberlab.realtime.sse import last_id

EDGE = 2**53
MAX = 2**63 - 1


def event(seq):
    mid = f"msg_{seq:026d}"
    return dict(event_id=f"evt_{seq:026d}", seq=seq, event_type="message.created",
                session_id="s", aggregate_type="message", aggregate_id=mid, actor_id="u",
                created_at=datetime(2026, 1, 1, tzinfo=UTC), visibility="student",
                payload_json=dict(message_id=mid, session_id="s", role="student", kind="text", hint_level=None))


async def history(seqs, limit=20, cursor=None):
    rows = [dict(item, student_id="u", payload_json=json.dumps(item["payload_json"]))
            for item in map(event, seqs)]
    result = Mock()
    result.mappings.return_value.all.return_value = rows
    db = SimpleNamespace(scalar=AsyncMock(return_value="s"), execute=AsyncMock(return_value=result))
    user = SimpleNamespace(role="student", user_id="u")
    response = await event_history(Request({"type": "http", "query_string": b""}), user, db, session_id="s",
                                   after_seq=0, cursor=cursor, limit=limit)
    db.scalar.assert_awaited_once()
    db.execute.assert_awaited_once()
    result.mappings.return_value.all.assert_called_once_with()
    if response.status_code != 200:
        raise AssertionError("history serialization failed")
    return response.body.decode("utf-8")


async def frames(after):
    subscribers = set()
    app = SimpleNamespace(state=SimpleNamespace(subscribers=subscribers))
    req = Request({"type": "http", "app": app, "headers": [(b"last-event-id", str(after).encode())]})

    async def batches(subscription, wake):
        position = last_id(subscription.request)
        if position != after or subscription.scope != "session" or subscription.target != "s":
            raise AssertionError("unexpected subscription")
        yield []
        yield [Event(**event(seq)) for seq in (EDGE + 1, MAX) if seq > position]

    with patch.object(Subscription, "read", autospec=True, return_value=[]) as read, \
            patch.object(Subscription, "batches", autospec=True, side_effect=batches) as fetch:
        response = await stream(req, "session", "s")
        chunks = [chunk async for chunk in response.body_iterator]
        read.assert_awaited_once()
        fetch.assert_called_once()
    if subscribers or len(chunks) < 2 or chunks[0] != ": ping\n\n":
        raise AssertionError("stream framing or subscription cleanup failed")
    return chunks


async def wire():
    first = await history([EDGE - 1, EDGE], limit=1)
    cursor = json.loads(first)["next_cursor"]
    if not cursor:
        raise AssertionError("missing history cursor")
    return dict(first=first, last=await history([EDGE], limit=1, cursor=cursor), empty=await history([]),
                all=await history([EDGE - 1, EDGE, EDGE + 1, MAX]),
                frames=await frames(EDGE), replay=await frames(EDGE + 1))


if __name__ == "__main__":
    print(json.dumps(asyncio.run(wire()), separators=(",", ":")))
