"""W2 E01 configuration flows through real API reads and independently committed data."""
from datetime import timedelta

from sqlalchemy import func, select, text
from test_classes import classes_api as classes_api
from test_events_sse import lab as lab
from test_weights import BODY, CLASS, GLOBAL, OTHER, VALUES, weights as weights


async def test_scheduled_class_weights_preserve_existing_snapshot(lab, weights):
    engine, _ = lab

    async def read_class():
        response = await weights(CLASS, "t1", None)
        assert response.status_code == 200
        return response.json()

    global_row = await weights(GLOBAL)
    assert global_row.status_code == 200 and global_row.json()["scope"] == "global"
    assert await read_class() == global_row.json()
    override = await weights(CLASS, "t1", BODY | {"config_json": OTHER})
    assert override.status_code == 200 and override.json()["scope"] == "class"
    assert await read_class() == override.json()
    original = override.json()["weight_config_id"]
    async with engine.begin() as writer:
        # Fixture only. Evaluation creation by the consumer belongs to a later wave.
        await writer.execute(text("""
            INSERT INTO evaluations (evaluation_id, session_id, student_id, status, weight_config_id, weights_snapshot)
            SELECT 'ev', 'sa', 's3', 'auto_draft', weight_config_id, config_json
            FROM weight_configs WHERE weight_config_id=:id
        """), {"id": original})
    async with engine.connect() as clock:
        due = await clock.scalar(select(func.statement_timestamp())) + timedelta(seconds=3)
        scheduled = await weights(CLASS, "t1", BODY | {"effective_from": due.isoformat()})
        assert scheduled.status_code == 200 and scheduled.json()["is_active"] is False
        assert await read_class() == override.json()
        await clock.execute(text("SELECT pg_sleep_until(:due)"), {"due": due})
    active = await read_class()
    assert active == scheduled.json() | {"is_active": True}
    assert active["config_json"] == VALUES and active["version"] == 2
    assert (await weights(GLOBAL, body=None)).json() == global_row.json()
    async with engine.connect() as reader:
        snapshot = await reader.execute(text("SELECT weight_config_id, weights_snapshot FROM evaluations WHERE evaluation_id='ev'"))
        assert snapshot.one() == (original, OTHER)
