"""Authenticated SSE endpoint (§3.7)."""
import asyncio
import json
from contextlib import aclosing, asynccontextmanager, suppress

from fastapi import APIRouter, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from cyberlab.db.session import DATABASE_URL
from cyberlab.realtime.sse import Scope, Subscription, listen


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.subscribers = set()
    task = asyncio.create_task(listen(DATABASE_URL, app.state.subscribers))
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


router = APIRouter(lifespan=lifespan)


class EventStream(StreamingResponse):
    lifetime = 1800

    async def stream_response(self, send):
        deadline = asyncio.timeout(self.lifetime)
        async with aclosing(self.body_iterator):
            try:
                async with deadline:
                    await super().stream_response(send)
            except TimeoutError:
                if not deadline.expired():
                    raise
                with suppress(TimeoutError):
                    await asyncio.wait_for(send({"type": "http.response.body", "body": b""}), 0.1)


@router.get("/events/stream", response_class=StreamingResponse)
async def stream(request: Request, scope_type: Scope, scope_id: str) -> StreamingResponse:
    subscription = Subscription(request, scope_type, scope_id)
    await subscription.read()

    async def frames():
        wake = asyncio.Event()
        request.app.state.subscribers.add(wake)
        try:
            async for batch in subscription.batches(wake):
                if not batch:
                    yield ": ping\n\n"
                for event in batch:
                    data = json.dumps(jsonable_encoder(event), separators=(",", ":"))
                    yield f"id: {event.seq}\nevent: {event.event_type}\ndata: {data}\nretry: 3000\n\n"
        finally:
            request.app.state.subscribers.discard(wake)

    return EventStream(frames(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})
