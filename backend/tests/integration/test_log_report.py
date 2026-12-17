"""R-057 / US-008: atomic report from a committed, already claimed task."""
import json
from datetime import UTC, timedelta

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from test_classes import classes_api as classes_api
from test_evaluation_read import finish
from test_log_end import practice as practice
from test_log_session_start import log_api as log_api

from cyberlab.dispatcher.handlers import log_report as handler

TASK = "tsk_" + "2" * 26
RID = "rpt_" + "2" * 26


@pytest.fixture
async def report_claim(practice, migrated_database, monkeypatch, request):
    submitted = getattr(request, "param", True)
    _, engine, _, grade = await finish(practice, migrated_database, monkeypatch, submitted)
    sid = grade["session_id"]
    payload = dict(session_id=sid, evaluation_id=grade["evaluation_id"], report_id=RID, report_version=1)
    async with engine.begin() as db:
        started = await db.scalar(text("""
            INSERT INTO agent_tasks(task_id,session_id,requester_id,agent_kind,task_kind,status,priority,
                attempts,max_attempts,started_at,idempotency_key,input_json,timeout_seconds)
            VALUES (:task,:sid,:actor,'reporter','report_draft','running',5,1,2,now(),:key,CAST(:p AS jsonb),30)
            RETURNING started_at
        """), dict(task=TASK, sid=sid, actor="t1" if submitted else "s1",
                   key="log-report:" + sid, p=json.dumps(payload)))
    worker = create_async_engine(migrated_database.role_urls["cyberlab_worker"])
    notices = []

    async def observe(seq):
        async with engine.connect() as db:
            notices.append((await db.execute(text("""
                SELECT e.event_type,e.visibility,e.aggregate_type,e.aggregate_id,e.payload_json,t.status
                FROM events e JOIN reports r USING(session_id) JOIN agent_tasks t USING(session_id)
                WHERE e.seq=:seq AND t.task_id=:tid AND r.report_id=:rid
            """), dict(seq=seq, tid=TASK, rid=RID))).one())

    async def execute(attempt=1, token=started, role=worker):
        async with AsyncSession(role) as db:
            return await handler.complete_log_report(db, TASK, attempt, token)

    monkeypatch.setattr(handler.bus, "notify_committed", observe)
    try:
        yield engine, worker, execute, grade, notices, started
    finally:
        await worker.dispose()


@pytest.mark.parametrize("report_claim", [True, False], indirect=True)
async def test_draft_and_postcommit(report_claim):
    engine, _, execute, grade, notices, started = report_claim
    absent = grade["practical_score"] is None
    if not absent:
        assert grade["practical_score"] == 0
        async with engine.begin() as db:
            await db.execute(text("""UPDATE evaluations SET evidence_refs=evidence_refs ||
                '{"missing_items":["suspicious_source","timeline","remediation"],"components":["private-probe"]}'"""))
    with pytest.raises(PermissionError):
        await execute(role=engine)
    assert not await execute(2) and not await execute(token=started - timedelta(seconds=1))
    assert not notices and await execute() and not await execute()
    async with engine.connect() as db:
        report = (await db.execute(text("SELECT * FROM reports"))).mappings().one()
        ended = await db.scalar(text("SELECT ended_at FROM sessions WHERE status='completed'"))
        task = (await db.execute(text("SELECT * FROM agent_tasks WHERE task_id=:tid"), dict(tid=TASK))).one()
    assert report["report_id"] == RID and report["session_id"] == grade["session_id"]
    assert report["evaluation_id"] == grade["evaluation_id"] and report["student_id"] == "s1"
    assert report["status"] == "draft" and report["version"] == 1 and report["created_at"]
    assert report["student_notes"] is report["teacher_comment"] is report["archived_at"] is None
    stamp = ended.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    score = "证据不足，待教师复核。" if absent else "实战分：0.00（待教师复核）"
    missing = "提交" if absent else "可疑来源、时间线、处置建议"
    assert report["markdown_text"] == f"## 练习时间线\n练习结束：{stamp}\n\n## 实战评价\n{score}\n\n## 缺失证据\n{missing}"
    assert report["sections_json"] == dict(degraded=True,
        sections=[dict(heading=h, source_refs=[]) for h in ("练习时间线", "实战评价", "缺失证据")],
        missing_evidence=["submission"] if absent else ["suspicious_source", "timeline", "remediation"])
    assert task.output_json == {"report_id": RID} and task.finished_at >= started
    assert notices == [
        ("report.draft", "student", "report", RID, dict(report_id=RID, version=1, degraded=True), "succeeded"),
        ("task.succeeded", "admin", "task", TASK, dict(task_id=TASK, agent_kind="reporter",
            duration_ms=int((task.finished_at - started).total_seconds() * 1000)), "succeeded"),
    ]


@pytest.mark.parametrize("change", [
    "classes SET teacher_id='t2' WHERE class_id='a'",
    "class_members SET status='removed' WHERE student_id='s1'",
    "users SET status='disabled' WHERE user_id='s1'",
    "classes SET status='archived' WHERE class_id='a'",
    "scenarios SET version=2 WHERE scenario_id='logs'",
    "assignments SET class_id='b'",
    "evaluations SET student_id='s2'",
    "evaluations SET evidence_refs=evidence_refs-'degraded'",
    """agent_tasks SET input_json=input_json || '{"report_version":true}' WHERE agent_kind='reporter'""",
    """agent_tasks SET input_json=input_json || '{"evaluation_id":"other"}' WHERE agent_kind='reporter'""",
    "agent_tasks SET output_json='null'::jsonb WHERE agent_kind='reporter'",
    "rollback",
])
async def test_reject_or_rollback(report_claim, change, monkeypatch):
    engine, _, execute, _, notices, _ = report_claim
    if change == "rollback":
        append = handler.append_event

        async def fail_second(db, event):
            if event.event_type == "task.succeeded":
                raise ValueError("rollback")
            return await append(db, event)

        monkeypatch.setattr(handler, "append_event", fail_second)
    else:
        async with engine.begin() as db:
            assert (await db.exec_driver_sql("UPDATE " + change)).rowcount > 0
    async with engine.connect() as db:
        grade = (await db.execute(text("SELECT * FROM evaluations"))).one()
        count = await db.scalar(text("SELECT count(*) FROM events"))
    with pytest.raises(ValueError, match="rollback" if change == "rollback" else "Invalid report source"):
        await execute()
    async with engine.connect() as db:
        assert not notices and not await db.scalar(text("SELECT count(*) FROM reports"))
        assert await db.scalar(text("SELECT count(*) FROM events")) == count
        assert (await db.execute(text("SELECT * FROM evaluations"))).one() == grade
        assert await db.scalar(text("SELECT status FROM sessions")) == "completed"
        assert await db.scalar(text("SELECT status FROM agent_tasks WHERE agent_kind='reporter'")) == "running"


async def test_full_score_and_no_overwrite(report_claim):
    engine, _, execute, _, notices, _ = report_claim
    async with engine.begin() as db:
        await db.execute(text("""UPDATE evaluations SET practical_score=100,
            evidence_refs=evidence_refs || '{"missing_items":[]}'"""))
    assert await execute()
    async with engine.begin() as db:
        before = (await db.execute(text("SELECT * FROM reports"))).one()
        assert before.markdown_text.endswith("## 实战评价\n实战分：100.00（待教师复核）\n\n## 缺失证据\n无")
        assert before.sections_json["missing_evidence"] == []
        await db.execute(text("""UPDATE agent_tasks SET status='running', output_json=NULL, finished_at=NULL
            WHERE agent_kind='reporter'"""))
    with pytest.raises(ValueError, match="Invalid report source"):
        await execute()
    async with engine.connect() as db:
        assert (await db.execute(text("SELECT * FROM reports"))).one() == before
    assert len(notices) == 2
