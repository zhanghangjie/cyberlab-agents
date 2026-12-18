"""Validate the complete historical initial review against the frozen report."""
import re
from types import SimpleNamespace

from sqlalchemy import text

from cyberlab.common.config.codec import decode
from cyberlab.common.db.repositories.reports import verify_report
from cyberlab.common.review_scores import DIMENSIONS, MANUAL, number, score_review, snapshot


def _check(valid):
    if not valid:
        raise ValueError("Invalid review record")


def check_confirmation_status(report):
    _check(report.status == "student_confirmed")


async def _confirmation_events(db, report_id):
    return (await db.execute(text("""
        SELECT aggregate_type, aggregate_id, session_id, actor_id, visibility, payload_json
        FROM events WHERE event_type='report.student_confirmed'
          AND (aggregate_id=:rid OR payload_json->>'report_id'=:rid) LIMIT 2
    """), {"rid": report_id})).all()


async def verify_new_confirmation(db, row, report):
    """While holding the report lock, reject a draft with prior confirmation evidence."""
    await verify_report(db, row, report)
    _check(not await _confirmation_events(db, report.report_id))


async def verify_confirmation(db, row, report):
    check_confirmation_status(report)
    await verify_report(db, row, report)
    events = await _confirmation_events(db, report.report_id)
    check_confirmation_events(report, events)


def check_confirmation_events(report, events):
    _check(len(events) == 1)
    event = events[0]
    _check(event[:5] == ("report", report.report_id, report.session_id, report.student_id, "teacher"))
    _check(event.payload_json == {"report_id": report.report_id, "version": 1}
           and type(event.payload_json["version"]) is int)


def _revision(raw):
    data = decode(raw)
    _check(isinstance(data, dict) and type(data["version"]) is int)
    # Python would otherwise compare true/false equal to 1/0 in JSONB snapshots.
    for value in (*data["scores"].values(), data["weighted_total"], data["process_penalty"]):
        if value is not None:
            number(value)
    _check(not any(type(v) is bool for v in data["weights_snapshot"].values()))
    return data


def check_review_header(row):
    _check(row.version == 2 and row.status == "confirmed" and row.confirmed_at and row.evaluator_teacher_id)


async def verify_review(db, row, report):
    check_review_header(row)
    revisions = (await db.execute(text("""
        SELECT revision_id, teacher_id, created_at, revision_kind, reason,
               CAST(old_scores_json AS text) AS prior, CAST(new_scores_json AS text) AS final
        FROM evaluation_revisions WHERE evaluation_id=:eid LIMIT 2
    """), {"eid": row.evaluation_id})).all()
    before = check_review_revisions(row, revisions)
    await verify_confirmation(db, before, report)
    return before


def check_review_revisions(row, revisions):
    _check(len(revisions) == 1)
    revision = revisions[0]
    _check(re.fullmatch(r"rev_[0-7][0-9A-HJKMNP-TV-Z]{25}", revision.revision_id))
    _check(revision.revision_kind == "initial_review" and revision.reason is None
           and revision.teacher_id == row.evaluator_teacher_id and revision.created_at == row.confirmed_at)
    old, new = _revision(revision.prior), _revision(revision.final)
    before = SimpleNamespace(**dict(row._mapping))
    before.version, before.status = 1, old["status"]
    before.comment_text = old["comment_text"]
    before.confirmed_at = before.evaluator_teacher_id = before.weighted_total = None
    for key in DIMENSIONS:
        setattr(before, key + "_score", old["scores"][key])
    _check(old == snapshot(before) and new == snapshot(row))
    manual = {key: new["scores"][key] for key in MANUAL}
    supplement = row.practical_score if before.status == "missing_evidence" else None
    _check(score_review(old, manual, supplement, row.comment_text) == new)
    return before
