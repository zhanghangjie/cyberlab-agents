import pytest
from cyberlab.events.types import EVENT_SCHEMAS, validate_payload_safety


def test_50_event_types():
    assert len(EVENT_SCHEMAS) == 50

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
