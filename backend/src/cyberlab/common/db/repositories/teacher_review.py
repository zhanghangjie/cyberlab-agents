"""Atomic initial review. The caller owns the API transaction and postcommit notices."""
from datetime import UTC, timedelta

from sqlalchemy import select, text

from cyberlab.common.config.codec import decode, encode
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.evaluation_read import read_evaluation
from cyberlab.common.db.repositories.evaluation_review import verify_confirmation, verify_review
from cyberlab.common.db.repositories.reports import ReportDenied, lock_report_scope
from cyberlab.common.review_scores import score_review, snapshot
from cyberlab.db.models.events import Event
from cyberlab.db.models.reports import Report
from cyberlab.events.store import append_event


async def _grading_time(db, assignment_id):
    now, deadline, due, raw = (await db.execute(text("""
        SELECT clock_timestamp(), grading_deadline, due_at,
               CASE WHEN grading_deadline IS NULL AND due_at IS NOT NULL THEN
                   (SELECT CAST(config_json AS text) FROM system_config WHERE config_key='grading.deadline_days')
               END
        FROM assignments WHERE assignment_id=:aid
    """), {"aid": assignment_id})).one()
    if deadline is None and due is not None:
        days = decode(raw)
        if type(days) is not int or not 1 <= days <= 365:
            raise ValueError
        deadline = due.astimezone(UTC) + timedelta(days=days)
    if deadline is not None and now > deadline:
        raise ReportDenied("EVALUATION_LOCKED")
    return now


async def initial_review(db, user, eid, reauthenticate, keys, expected, manual, practical, comment):
    if user.role != "teacher" or "\0" in eid:
        raise ReportDenied("FORBIDDEN")
    sid = await db.scalar(text("SELECT session_id FROM evaluations WHERE evaluation_id=:eid"), {"eid": eid})
    if sid is None:
        raise ReportDenied("FORBIDDEN")
    row = await lock_report_scope(db, sid, user, reauthenticate, review_id=eid)
    reports = (await db.scalars(select(Report).where(Report.session_id == sid))).all()
    if row.evaluation_id != eid or any(r.student_id != row.student_id or r.evaluation_id != eid for r in reports):
        raise ReportDenied("FORBIDDEN")
    if keys and keys != [("initial-review:" + eid).encode()]:
        raise ReportDenied("VALIDATION_ERROR")
    if expected != row.version:
        raise ReportDenied("EVALUATION_VERSION_CONFLICT")
    if row.class_status != "active" or row.status not in ("auto_draft", "missing_evidence"):
        raise ReportDenied("EVALUATION_LOCKED")
    at = await _grading_time(db, row.assignment_id)
    if row.session_status != "completed" or row.version != 1 or len(reports) > 1:
        raise ValueError
    if not reports or reports[0].status != "student_confirmed":
        raise ReportDenied("REPORT_NOT_CONFIRMED")
    await verify_confirmation(db, row, reports[0])
    if await db.scalar(text("""
        SELECT 1 FROM evaluation_revisions WHERE evaluation_id=:eid
        UNION ALL
        SELECT 1 FROM events WHERE event_type IN ('evaluation.teacher_reviewed', 'evaluation.confirmed')
          AND (aggregate_id=:eid OR payload_json->>'evaluation_id'=:eid)
        LIMIT 1
    """), {"eid": eid}):
        raise ValueError
    old = snapshot(row)
    try:
        new = score_review(old, manual, practical, comment)
    except (ValueError, ArithmeticError):
        raise ReportDenied("VALIDATION_ERROR") from None
    params = dict(eid=eid, teacher=user.user_id, at=at)
    result = await db.execute(text("""
        UPDATE evaluations SET version=2, status='confirmed', evaluator_teacher_id=:teacher, confirmed_at=:at,
            practical_score=:practical, innovation_score=:innovation, teamwork_score=:teamwork,
            literacy_score=:literacy, weighted_total=:total, comment_text=:comment
        WHERE evaluation_id=:eid AND version=1
    """), dict(params, **new["scores"], total=new["weighted_total"], comment=comment))
    if result.rowcount != 1:
        raise ValueError
    await db.execute(text("""
        INSERT INTO evaluation_revisions(revision_id,evaluation_id,teacher_id,revision_kind,
                                         old_scores_json,new_scores_json,created_at)
        VALUES (:rid,:eid,:teacher,'initial_review',CAST(:old AS jsonb),CAST(:new AS jsonb),:at)
    """), dict(params, rid=ClassesRepository.new_id("rev_"), old=encode(old), new=encode(new)))
    notices = []
    for name in ("evaluation.teacher_reviewed", "evaluation.confirmed"):
        payload = dict(evaluation_id=eid, version=2, weighted_total=float(new["weighted_total"]))
        if name == "evaluation.teacher_reviewed":
            payload["revision_kind"] = "initial_review"
        notices.append(await append_event(db, Event(
            event_id=ClassesRepository.new_id("evt_"), event_type=name, aggregate_type="evaluation",
            aggregate_id=eid, session_id=sid, actor_id=user.user_id, visibility="student", payload_json=payload,
        )))
    saved = await read_evaluation(db, user, eid, by_session=False)
    await verify_review(db, saved, reports[0])
    return saved, notices
