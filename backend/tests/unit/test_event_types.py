import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.events import Event
from cyberlab.events.store import append_event
from cyberlab.events.types import EVENT_SCHEMAS, validate_payload_safety


def test_event_types():
    assert EVENT_SCHEMAS["system.config_revision"][0] == "admin"
    original = set("""
        session.started session.activated session.completing session.completed session.aborted session.failed
        sandbox.provisioning sandbox.ready sandbox.running sandbox.renewed sandbox.stopping sandbox.destroyed
        sandbox.failed sandbox.orphaned sandbox.reaped task.queued task.running task.succeeded task.failed
        task.cancelled message.created hint.granted policy.blocked policy.masked flag.captured log.submitted
        sim.stepped sim.finished artifact.created artifact.checked artifact.rejected artifact.executed
        artifact.exec_failed evaluation.auto_draft evaluation.missing_evidence evaluation.retry_requested
        evaluation.teacher_reviewed evaluation.confirmed report.draft report.student_confirmed report.returned
        report.teacher_reviewed report.archived profile.updated terminal.open terminal.close blackboard.updated
        weight.admin_mutation system.config_updated user.admin_mutation class.admin_mutation system.reconciled
    """.split())
    assert len(original) == 52
    assert EVENT_SCHEMAS.keys() == original | {"system.config_revision", "assignment.mutation"}
    assert len(EVENT_SCHEMAS) == 54


def test_assignment_audit_schema():
    from typing import Literal

    key = "assignment.mutation"
    assert EVENT_SCHEMAS[key] == ("admin", {"operation": Literal["create", "patch"], "changed_fields": list[str]})
    required = ["max_attempts", "scenario_id", "status"]
    optional = ["due_at", "grading_deadline", "start_at", "title"]
    validate_payload_safety(key, dict(operation="create", changed_fields=required))
    validate_payload_safety(key, dict(operation="create", changed_fields=sorted(required + optional)))
    validate_payload_safety(key, dict(operation="patch", changed_fields=sorted(optional + ["status", "max_attempts"])))


@pytest.mark.parametrize("bad", [
    {"visibility": "student"}, {"visibility": "teacher"}, {"aggregate_type": "class"}, {"session_id": "s"},
    {"actor_id": None}, {"actor_id": " "}, {"aggregate_id": ""}, {"aggregate_id": 1}, {"event_id": None},
    {"payload_json": {}}, {"payload_json": {"operation": "patch"}}, {"payload_json": {"changed_fields": ["title"]}},
    {"payload_json": {"operation": "patch", "changed_fields": ["title"], "new": "redacted"}},
    {"payload_json": {"operation": "patch", "changed_fields": ["title"], "raw_input": "redacted"}},
    *[{"payload_json": {"operation": "patch", "changed_fields": fields}} for fields in (
        None, [], "title", [None], ["scenario_id"], ["assigned_by"], ["status", "status"],
        ["title", "due_at"], ["password"], ["fla" "g{fixture}"],
    )],
    *[{"payload_json": {"operation": "create", "changed_fields": fields}} for fields in (
        ["max_attempts", "scenario_id"], ["max_attempts", "status"], ["scenario_id", "status"],
    )],
    {"payload_json": {"operation": "delete", "changed_fields": ["status"]}},
])
async def test_assignment_audit_denied_before_sequence(bad):
    fields = dict(event_id="e", event_type="assignment.mutation", aggregate_type="assignment",
                  aggregate_id="a", actor_id="t", visibility="admin",
                  payload_json={"operation": "patch", "changed_fields": ["title"]})
    # An unbound session would fail on the first SQL statement, before sequence allocation.
    async with AsyncSession() as db, db.begin():
        with pytest.raises(ValueError, match="Invalid|Sensitive"):
            await append_event(db, Event(**(fields | bad)))


@pytest.mark.parametrize("visibility", ["", "public", "Student", 1, []])
async def test_invalid_visibility_rejected_before_sql(visibility):
    event = Event(event_id="e", event_type="session.completing", aggregate_type="session",
                  aggregate_id="s", session_id="s", actor_id="u", visibility=visibility,
                  payload_json={"session_id": "s", "reason": "manual"})
    # The unbound session would fail at the first SQL statement.
    async with AsyncSession() as db, db.begin():
        with pytest.raises(ValueError, match="visibility"):
            await append_event(db, event)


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

@pytest.mark.parametrize("bad", [
    {"version": True}, {"version": 0}, {"restored_from": 2}, {"restored_from": False},
    {"previous": "raw"}, {"previous": {"hidden": "data"}}, {"previous": None},
    {"previous": 129}, {"extra": 1},
])
async def test_invalid_revision_rejected_before_sequence(bad):
    from datetime import datetime, timezone

    payload = dict(version=2, previous=32, restored_from=None) | bad
    event = Event(event_type="system.config_revision", aggregate_type="system_config",
                  aggregate_id="elo.k_factor", payload_json=payload,
                  actor_id="admin", created_at=datetime.now(timezone.utc))
    async with AsyncSession() as db, db.begin():
        with pytest.raises(ValueError):
            await append_event(db, event)
