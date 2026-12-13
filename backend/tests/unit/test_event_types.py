import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.events import Event
from cyberlab.events.store import append_event
from cyberlab.events.types import EVENT_SCHEMAS, validate_payload_safety


def test_52_event_types():
    assert len(EVENT_SCHEMAS) == 52

@pytest.mark.parametrize("nested", [{"hidden": "example"}, {"value": "fla" "g{fixture}"}])
def test_payload_no_flag_hidden(nested):
    with pytest.raises(ValueError, match="Sensitive event payload"):
        validate_payload_safety("sandbox.ready", dict(sandbox_id="sb", state="ready", endpoint={"data": [nested]}, lease_expires_at=None))

@pytest.mark.parametrize("bad", [{"changed": False}, {"operation": "other"}, {"student_ids": ["s"]},
                                 {"operation": "members_add"}, {"operation": "member_remove"}, {"name": "x"}])
def test_class_audit_schema(bad):
    key = "class.admin_mutation"
    assert EVENT_SCHEMAS[key][0] == "admin"
    with pytest.raises(ValueError):
        validate_payload_safety(key, {"operation": "class_patch", "changed": True, "student_ids": []} | bad)


@pytest.mark.parametrize("bad", [
    {"operation": "other"}, {"changed_fields": ["password_hash"]}, {"changed_fields": []},
    {"changed_fields": ["status", "role"]}, {"changed_fields": ["role", "role"]},
    {"operation": "create"}, {"operation": "reset_password"}, {"username": "1"},
])
def test_user_audit_schema(bad):
    key = "user.admin_mutation"
    assert EVENT_SCHEMAS[key][0] == "admin"
    payload = {"operation": "patch", "changed_fields": ["role", "status"]}
    validate_payload_safety(key, payload)
    with pytest.raises(ValueError):
        validate_payload_safety(key, payload | bad)


@pytest.mark.parametrize("bad", [{"scope": "session"}, {"version": 0}, {"version": True}, {"version": 1.0},
                                 {"version": None}, {"scope": None}, {"raw_input": "secret"}, {"config_json": {}}])
def test_weight_audit_schema(bad):
    assert EVENT_SCHEMAS["weight.admin_mutation"][0] == "admin"
    with pytest.raises(ValueError):
        validate_payload_safety("weight.admin_mutation", {"scope": "global", "version": 1} | bad)


@pytest.mark.parametrize("bad", [{"visibility": "teacher"}, {"visibility": "student"}, {"actor_id": None},
                                 {"session_id": "s"}, {"aggregate_type": "class"}, {"aggregate_id": ""}])
async def test_weight_audit_envelope_rejected_before_sequence(bad):
    fields = dict(event_id="e", event_type="weight.admin_mutation", aggregate_type="weight_config",
                  aggregate_id="w", actor_id="a", payload_json={"scope": "class", "version": 1})
    async with AsyncSession() as db, db.begin():
        with pytest.raises(ValueError, match="weight audit envelope"):
            await append_event(db, Event(**(fields | bad)))
