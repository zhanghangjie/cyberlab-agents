"""US-010 / US-007: actual worker grants, configured weights and committed D7 evidence."""
import json

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from test_classes import classes_api as classes_api
from test_log_session_start import START, log_api as log_api

from cyberlab.agents.evaluator import score_log
from cyberlab.common.db.repositories.evaluation import read_log_evidence
from cyberlab.dispatcher.handlers.log_evaluation import assess_log_session

STAMP = "2026-03-01T02:14:00Z"
A, B = "192.0.2.1", "192.0.2.2"
HIDDEN = dict(
    suspicious_sources=[dict(source_ip=x) for x in (A, B)],
    timeline_truth=[dict(event_id=str(i), occurred_at=STAMP, source_ip=A, event_type=str(i)) for i in range(4)],
    expected_remediation=[dict(action_code=str(i)) for i in range(4)],
    private="hidden-canary",
)
ITEMS = dict(
    suspicious_sources=[dict(source_ip=x, reason="sample") for x in (A, B, "192.0.2.3")],
    timeline=[dict(occurred_at=STAMP, source_ip=A, event_type=str(i), description="sample") for i in range(3)],
    remediation=[dict(action_code=str(i), target="x", description="sample") for i in range(2)],
    notes="student-canary",
)


async def test_worker_reads_historical_log(log_api, migrated_database, caplog):
    send, engine, assignments = log_api
    start = await send("POST", START, json=dict(assignment_id=assignments[0], client_request_id="score-log-01"))
    assert start.status_code == 202
    sid = start.json()["session"]["session_id"]
    url = migrated_database.role_urls["cyberlab_worker"]
    worker = create_async_engine(url)

    async def compute():
        async with AsyncSession(worker) as db:
            return await assess_log_session(db, sid)

    try:
        async with engine.begin() as db:
            await db.execute(text("UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden}',CAST(:h AS jsonb)) "
                                  "WHERE scenario_id='logs'"), {"h": json.dumps(HIDDEN)})
        assert (await compute()).missing_items == ["submission"]
        sub = dict(version=2, submission_id="sub_" + "0" * 26, client_seq=7, items=ITEMS)
        async with engine.begin() as db:
            await db.execute(text("UPDATE sim_runs SET status='submitted', state_json=state_json || CAST(:patch AS jsonb) "
                                  "WHERE session_id=:sid"), {"sid": sid, "patch": json.dumps(dict(submission=sub, submitted_at=STAMP))})
        async with AsyncSession(worker) as db:
            snapshot = await read_log_evidence(db, sid)
        assert "private" not in snapshot[0]
        result = await compute()
        assert result == await compute()
        assert [c.score for c in result.components] == [80, 75, 50]
        assert result.practical_score == 68.33
        for secret in (A, B, "sample", "hidden-canary", "student-canary", sub["submission_id"]):
            assert secret not in result.model_dump_json() + caplog.text
        for change in (
            "UPDATE sessions SET scenario_version=2",
            "UPDATE sim_runs SET seed='other'",
            "UPDATE sim_runs SET state_json=jsonb_set(state_json,'{submission,items,timeline,0,occurred_at}', '0')",
            "UPDATE scenarios SET spec_json=jsonb_set(spec_json,'{hidden,suspicious_sources}', 'null')",
            "INSERT INTO sim_runs (sim_run_id,session_id,scenario_id,seed,state_json) "
            "SELECT 'duplicate',session_id,scenario_id,seed,state_json FROM sim_runs",
        ):
            async with engine.connect() as db:
                assert (await db.execute(text(change))).rowcount
                with pytest.raises(ValueError, match="^Invalid log evidence$"):
                    await read_log_evidence(db, sid)
        async def set_weights(values):
            async with engine.begin() as db:
                await db.execute(text("UPDATE system_config SET config_json=CAST(:w AS jsonb) "
                                      "WHERE config_key='evaluation.log_weights'"), {"w": json.dumps(values)})

        await set_weights(dict(suspicious_source=0.5, timeline=0.3, remediation=0.2))
        assert (await compute()).practical_score == 72.5
        assert score_log(*snapshot) == result
        await set_weights({})
        with pytest.raises(ValueError, match="^Invalid assessment input$"):
            await compute()
    finally:
        await worker.dispose()
