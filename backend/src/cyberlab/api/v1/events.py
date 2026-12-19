"""Authenticated history and SSE endpoints (§3.3.19, §3.7)."""
import asyncio
import json
import re
from base64 import urlsafe_b64encode
from contextlib import aclosing, asynccontextmanager, suppress
from typing import Literal

from fastapi import APIRouter, FastAPI, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import StreamingResponse

from cyberlab.api.deps import SnapshotUser
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.errors import error_responses
from cyberlab.api.schemas.events import EventView
from cyberlab.api.v1.classes import Database, Limit, _after
from cyberlab.common.config.codec import encode
from cyberlab.common.db.repositories.event_read import list_events
from cyberlab.db.session import DATABASE_URL
from cyberlab.events.types import EVENT_SCHEMAS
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


def _event_boundary(after_seq: str, cursor: str | None) -> int:
    if not re.fullmatch("[0-9]{1,19}", after_seq) or int(after_seq) >= 2**63:
        raise ValueError
    if cursor is None:
        return int(after_seq)
    if len(cursor) > 28:
        raise ValueError
    key = _after(cursor)
    if not key or not re.fullmatch("[1-9][0-9]{0,18}", key) or int(key) >= 2**63:
        raise ValueError
    if urlsafe_b64encode(f":{key}".encode()).decode() != cursor:
        raise ValueError
    return max(int(after_seq), int(key))


@router.get("/events", response_model=Page[EventView], responses=error_responses(400, 401, 403, 500))
async def event_history(
    request: Request, user: SnapshotUser, db: Database, session_id: str | None = None,
    event_type: str | None = None, visibility: Literal["student", "teacher", "admin"] | None = None,
    after_seq: int = Query(0, ge=0, le=2**63 - 1), cursor: str | None = None, limit: Limit = 20,
) -> Response:
    try:
        if session_id is not None and (not session_id.strip() or "\0" in session_id):
            raise ValueError
        if event_type is not None and event_type not in EVENT_SCHEMAS:
            raise ValueError
        after = _event_boundary(request.query_params.get("after_seq", str(after_seq)), cursor)
    except ValueError:
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    try:
        page = await list_events(db, user, session_id=session_id, event_type=event_type,
                                 visibility=visibility, after=after, limit=limit)
        if page is not None:
            # Keep Decimal configuration values as JSON numbers (§3.8.5).
            data = page.model_dump()
            for item in data["items"]:
                item["created_at"] = item["created_at"].isoformat()
            return Response(encode(data), media_type="application/json", headers={"Cache-Control": "no-store"})
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
    raise PlatformError(403, "FORBIDDEN", "Forbidden")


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
