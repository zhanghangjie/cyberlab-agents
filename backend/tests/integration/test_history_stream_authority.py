"""D21-B L02, L06–09. Recheck history and an open subscription (§3.3.19, §3.7)."""
import asyncio
from contextlib import aclosing
from datetime import UTC, datetime

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker
from test_event_history_pg import history as history, page
from test_events_sse import classes_api as classes_api, lab as lab, subscribe
from test_history_stream_handoff import message
from test_report_generate import rejected

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.db.models.events import Event
from cyberlab.events.store import append_event


@pytest.mark.parametrize("change,status,code", [
    ("transfer", 403, "FORBIDDEN"),
    ("disable", 403, "USER_DISABLED"),
    ("rotate", 401, "UNAUTHENTICATED"),
    ("demote", 403, "FORBIDDEN"),
])
async def test_revocation_across_history_and_stream(lab, history, change, status, code):
    write = async_sessionmaker(lab[0])
    async with write.begin() as tx:
        first = await message(tx, "first")
        second = await message(tx, "staff", level="teacher")
    cursor = page(await history("t1", session_id="sa", limit=1), "first")
    assert cursor
    assert page(await history("t1", session_id="sa", after_seq=second)) is None
    stream = subscribe("t1", "session", "sa", (str(first).encode(),))
    await stream.read()
    wake = asyncio.Event()
    async with aclosing(stream.batches(wake)) as batches, asyncio.timeout(8):
        assert [e.seq for e in await anext(batches)] == [second]
        statements = {
            "transfer": "UPDATE classes SET teacher_id='t2' WHERE class_id='a'",
            "disable": "UPDATE users SET status='disabled' WHERE user_id='t1'",
            "rotate": "UPDATE users SET password_hash='rotated' WHERE user_id='t1'",
            "demote": "UPDATE users SET role='student' WHERE user_id='t1'",
        }
        async with write.begin() as tx:
            changed = await tx.execute(text(statements[change]))
            assert changed.rowcount == 1
            third = await message(tx, "new")
        wake.set()
        assert await anext(batches, None) is None
        assert stream.cursor == second
    for position in (dict(cursor=cursor), dict(after_seq=third)):
        rejected(await history("t1", session_id="sa", **position), status, code)
    with pytest.raises(PlatformError) as denied:
        await subscribe("t1", "session", "sa", (str(second).encode(),)).read()
    assert (denied.value.status_code, denied.value.code) == (status, code)
    if change == "transfer":
        assert page(await history("t2", session_id="sa"), "first", "staff", "new") is None
        new = subscribe("t2", "session", "sa")
        await new.read()
        assert [e.seq for e in await new.read()] == [first, second, third]


async def test_audit_and_filter_boundaries(lab, history):
    key = "sandbox.lease_ttl_seconds"
    audit = [
        ("class.admin_mutation", "class", "a", dict(operation="class_patch", changed=True, student_ids=[])),
        ("user.admin_mutation", "user", "s1", dict(operation="patch", changed_fields=["status"])),
        ("weight.admin_mutation", "weight_config", "w", dict(scope="class", version=1)),
        ("assignment.mutation", "assignment", "aa", dict(operation="patch", changed_fields=["title"])),
        ("system.config_revision", "system_config", key, dict(version=1, previous=3600, restored_from=None)),
        ("system.config_updated", "system_config", key, dict(config_key=key, updated_by="a1", effect_scope="snapshot")),
    ]
    async with async_sessionmaker(lab[0]).begin() as tx:
        first = await message(tx, "before")
        for kind, aggregate, aid, data in audit:
            await append_event(tx, Event(event_id=kind, event_type=kind, aggregate_type=aggregate, aggregate_id=aid,
                                         actor_id="a1", visibility="admin", payload_json=data, created_at=datetime.now(UTC)))
        staff = await append_event(tx, Event(event_id="confirmed", event_type="report.student_confirmed",
                                   aggregate_type="report", aggregate_id="r", session_id="sa", actor_id="s3",
                                   visibility="teacher", payload_json=dict(report_id="r", version=1)))
        last = await message(tx, "after")
    assert page(await history("a1"), "before", *(row[0] for row in audit), "confirmed", "after") is None
    assert page(await history("a1", session_id="sa"), "before", "confirmed", "after") is None
    for scope, target in (("class", "a"), ("session", "sa")):
        channel = subscribe("a1", scope, target)
        await channel.read()
        assert [e.seq for e in await channel.read()] == [first, staff, last]

    filtered = await history("t1", session_id="sa", event_type="message.created")
    assert page(filtered, "before", "after") is None
    filtered_tail = filtered.json()["items"][-1]["seq"]
    # Counterexample: a filtered tail would silently skip the earlier teacher-only event.
    wrong_scope = subscribe("t1", "session", "sa", (str(filtered_tail).encode(),))
    await wrong_scope.read()
    assert not await wrong_scope.read()
    fresh = subscribe("t1", "session", "sa")
    await fresh.read()
    assert [e.seq for e in await fresh.read()] == [first, staff, last]
