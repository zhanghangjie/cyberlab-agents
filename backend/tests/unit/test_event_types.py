import pytest
from cyberlab.events.types import EVENT_SCHEMAS, validate_payload_safety


def test_49_event_types():
    assert len(EVENT_SCHEMAS) == 49

@pytest.mark.parametrize("nested", [{"hidden": "example"}, {"value": "fla" "g{fixture}"}])
def test_payload_no_flag_hidden(nested):
    with pytest.raises(ValueError, match="Sensitive event payload"):
        validate_payload_safety("sandbox.ready", dict(sandbox_id="sb", state="ready", endpoint={"data": [nested]}, lease_expires_at=None))
