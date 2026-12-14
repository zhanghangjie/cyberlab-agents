"""Read the two R-056 detail views under one authentication and data snapshot."""
import json
from decimal import Decimal

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from cyberlab.api import deps
from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.evaluations import EvaluationView, ScoreSet, TeacherReviewRequest, WeightSet
from cyberlab.api.v1.classes import CurrentUser, Database
from cyberlab.common.db.repositories.evaluation_read import begin_snapshot, read_evaluation
from cyberlab.common.db.repositories.evaluation_review import verify_review
from cyberlab.common.db.repositories.reports import ReportDenied, linked_report
from cyberlab.common.db.repositories.teacher_review import initial_review
from cyberlab.events import bus


async def _snapshot(db: Database) -> None:
    # Router dependencies run before CurrentUser's first database lookup.
    await begin_snapshot(db)


router = APIRouter(dependencies=[Depends(_snapshot)])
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


@router.get("/sessions/{session_id}/evaluation", response_model=EvaluationView)
async def session_evaluation(session_id: str, user: CurrentUser, db: Database) -> EvaluationView:
    return await _detail(db, user, session_id, by_session=True)


@router.get("/evaluations/{evaluation_id}", response_model=EvaluationView)
async def evaluation_detail(evaluation_id: str, user: CurrentUser, db: Database) -> EvaluationView:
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


@review_router.post("/evaluations/{evaluation_id}/teacher-review", response_model=EvaluationView)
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
