"""Log evaluation reads under one authentication and data snapshot per request."""
import json
from base64 import urlsafe_b64encode
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, Request

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.errors import error_responses
from cyberlab.api.schemas.evaluations import EvaluationView, ScoreSet, TeacherReviewRequest, WeightSet
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.sessions import _list_instant
from cyberlab.api.v1.classes import CurrentUser, Database, Limit, _after, _class
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.common.db.repositories.evaluation_batch import verify_review_batch
from cyberlab.common.db.repositories.evaluation_read import list_class_evaluations, read_evaluation
from cyberlab.common.db.repositories.evaluation_review import verify_review
from cyberlab.common.db.repositories.reports import ReportDenied, linked_report
from cyberlab.common.db.repositories.teacher_review import initial_review
from cyberlab.events import bus


router = APIRouter()
_COMMENTS = {"auto_draft": "已按日志练习评分规则生成实战分，待教师复核。",
             "missing_evidence": "证据不足，请教师复核。"}
_ITEMS = ("suspicious_source", "timeline", "remediation")


def _weights(raw: str) -> WeightSet:
    values = json.loads(raw, parse_float=Decimal, parse_int=Decimal)
    if not isinstance(values, dict) or values.keys() != WeightSet.model_fields.keys():
        raise ValueError
    if not all(isinstance(v, Decimal) and 0 <= v <= 1 and v == v.quantize(Decimal("0.0001"))
               for v in values.values()) or sum(values.values()) != 1:
        raise ValueError
    return WeightSet.model_validate(values)


def _project(row) -> EvaluationView:
    missing = row.status == "missing_evidence"
    if (row.session_status != "completed" or row.version != 1 or row.comment_text != _COMMENTS[row.status]
            or not 0 <= row.process_penalty <= 20
            or any(v is not None for v in (row.innovation_score, row.teamwork_score, row.literacy_score,
                                           row.weighted_total, row.evaluator_teacher_id, row.confirmed_at))):
        raise ValueError
    if (row.practical_score is None) != missing or not missing and not 0 <= row.practical_score <= 100:
        raise ValueError
    refs = json.loads(row.refs)
    if (not isinstance(refs, dict) or refs["kind"] != "log_analysis" or refs["formula_version"] != "v1"
            or refs["degraded"] is not True
            or any(refs[k] != [] for k in ("event_ids", "sim_step_ids", "artifact_ids", "message_ids"))):
        raise ValueError
    items = refs["missing_items"]
    if (not isinstance(items, list) or missing and not items
            or not (items == ["submission"] and missing or items == [k for k in _ITEMS if k in items])):
        raise ValueError
    return _view(row, refs, items)


def _view(row, refs, items):
    return EvaluationView(
        evaluation_id=row.evaluation_id, session_id=row.session_id, student_id=row.student_id,
        evaluator_teacher_id=row.evaluator_teacher_id, confirmed_at=row.confirmed_at,
        scores=ScoreSet(practical=row.practical_score, innovation=row.innovation_score,
                        teamwork=row.teamwork_score, literacy=row.literacy_score),
        process_penalty=row.process_penalty, weighted_total=row.weighted_total,
        weights_snapshot=_weights(row.weights), comment_text=row.comment_text,
        evidence_refs=refs["event_ids"], missing_evidence=items, degraded=refs["degraded"],
        status=row.status, version=row.version, created_at=row.created_at,
    )


async def _detail(db, user, key, *, by_session):
    try:
        row = await read_evaluation(db, user, key, by_session=by_session)
    except PermissionError:
        raise PlatformError(403, "FORBIDDEN", "Forbidden") from None
    except LookupError:
        raise PlatformError(404, "NOT_FOUND", "Evaluation not found") from None
    except ValueError:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
    try:
        if row.version == 2:
            report = await linked_report(db, user, row.session_id, row)
            await verify_review(db, row, report)
            return _view(row, row.evidence_refs, row.evidence_refs["missing_items"])
        return _project(row)
    except ReportDenied:
        raise PlatformError(403, "FORBIDDEN", "Forbidden") from None
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None


def _evaluation_boundary(cursor):
    key = _after(cursor)
    if key is None:
        return None
    instant, evaluation_id = key.split("|")
    if not evaluation_id or urlsafe_b64encode(f":{key}".encode()).decode() != cursor:
        raise ValueError
    return _list_instant(instant), evaluation_id


@router.get("/classes/{class_id}/evaluations", response_model=Page[EvaluationView],
            responses=error_responses(400, 401, 403, 404, 500))
async def class_evaluations(
    class_id: str, user: deps.SnapshotUser, db: Database, student_id: str | None = None,
    status: Literal["auto_draft", "missing_evidence", "teacher_reviewed", "confirmed", "archived"] | None = None,
    from_time: str | None = Query(None, alias="from"), to: str | None = None,
    limit: Limit = 20, cursor: str | None = None,
) -> Page[EvaluationView]:
    try:
        if student_id is not None and (not student_id.strip() or "\0" in student_id):
            raise ValueError
        start = _list_instant(from_time) if from_time is not None else None
        end = _list_instant(to) if to is not None else None
        if start and end and start > end:
            raise ValueError
        after = _evaluation_boundary(cursor)
    except (ValueError, OverflowError):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    await _class(ClassesRepository(db), user, class_id, staff_only=True)
    try:
        rows, more = await list_class_evaluations(
            db, user, class_id, limit=limit, student_id=student_id, status=status, start=start, end=end, after=after,
        )
        await verify_review_batch(db, user, [row for row in rows if row.version == 2])
        items = [
            _view(row, row.evidence_refs, row.evidence_refs["missing_items"]) if row.version == 2
            else _project(row)
            for row in rows
        ]
        boundary = None
        if more:
            last = items[-1]
            key = f":{last.created_at.isoformat()}|{last.evaluation_id}"
            boundary = urlsafe_b64encode(key.encode()).decode()
        return Page[EvaluationView](items=items, next_cursor=boundary)
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None


@router.get("/sessions/{session_id}/evaluation", response_model=EvaluationView,
            responses=error_responses(401, 403, 404, 500))
async def session_evaluation(session_id: str, user: deps.SnapshotUser, db: Database) -> EvaluationView:
    return await _detail(db, user, session_id, by_session=True)


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationView,
            responses=error_responses(401, 403, 404, 500))
async def evaluation_detail(evaluation_id: str, user: deps.SnapshotUser, db: Database) -> EvaluationView:
    return await _detail(db, user, evaluation_id, by_session=False)


# POST must not inherit the GET router's read-only transaction.
review_router = APIRouter()


async def _notify_review(sequences):
    for seq in sequences:
        try:
            await bus.notify_committed(seq)
        except Exception:
            # The durable events can still be replayed, including the second notice.
            continue


@review_router.post("/evaluations/{evaluation_id}/teacher-review", response_model=EvaluationView,
                    responses=error_responses(400, 401, 403, 409, 500), openapi_extra={
    "parameters": [{
        "in": "header", "name": "Idempotency-Key", "required": False,
        "schema": {"type": "string", "minLength": 1},
        "description": (
            "If supplied, send exactly once. The raw value must match initial-review:{evaluation_id} byte for byte. "
            "Empty, duplicate or mismatched values return 400. Replays do not return a cached success."
        ),
    }],
})
async def teacher_review(evaluation_id: str, body: TeacherReviewRequest, request: Request,
                         user: CurrentUser, db: Database, tasks: BackgroundTasks) -> EvaluationView:
    async def reauthenticate():
        return await deps.get_current_user(request, await deps._bearer(request), db)

    try:
        manual, practical = body.exact_scores(await request.body())
    except (ArithmeticError, ValueError, RecursionError):
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters") from None
    keys = [value for name, value in request.scope["headers"] if name.lower() == b"idempotency-key"]
    try:
        row, notices = await initial_review(db, user, evaluation_id, reauthenticate, keys,
                                            body.expected_version, manual, practical, body.comment_text)
        view = _view(row, row.evidence_refs, row.evidence_refs["missing_items"])
    except ReportDenied as error:
        code = error.args[0]
        status = {"FORBIDDEN": 403, "VALIDATION_ERROR": 400}.get(code, 409)
        raise PlatformError(status, code, "Review request denied") from None
    except PlatformError:
        raise
    except Exception:
        raise PlatformError(500, "INTERNAL_ERROR", "Internal server error") from None
    tasks.add_task(_notify_review, notices)
    return view
