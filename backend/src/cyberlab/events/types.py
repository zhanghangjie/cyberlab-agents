from json import dumps
from re import IGNORECASE, compile
from typing import Literal

from cyberlab.common.config.codec import encode
from cyberlab.common.config.validation import validate_value

EVENT_SCHEMAS = {  # Phase2 §3.8
    "session.started": ("student", dict(session_id=str, assignment_id=str, scenario_id=str, scenario_kind=str, attempt_no=int)),
    "session.activated": ("student", dict(session_id=str, trigger=Literal['terminal', 'range'], sandbox_id=str | None)),
    "session.completing": ("student", dict(session_id=str, reason=str)),
    "session.completed": ("student", dict(session_id=str, end_reason=str, evaluation_id=str | None)),
    "session.aborted": ("student", dict(session_id=str, reason=Literal['heartbeat', 'ttl', 'sandbox_lost', 'admin'])),
    "session.failed": ("student", dict(session_id=str, error_code=str, retryable=bool)),
    "sandbox.provisioning": ("student", dict(sandbox_id=str, session_id=str, sandbox_kind=str, network_name=str)),
    "sandbox.ready": ("student", dict(sandbox_id=str, state=Literal['ready'], endpoint=dict | None, lease_expires_at=str | None)),
    "sandbox.running": ("student", dict(sandbox_id=str, session_id=str, trigger=Literal['terminal', 'range'])),
    "sandbox.renewed": ("student", dict(sandbox_id=str, lease_expires_at=str)),
    "sandbox.stopping": ("teacher", dict(sandbox_id=str, reason=str)),
    "sandbox.destroyed": ("student", dict(sandbox_id=str, session_id=str, reason=str, network_reclaimed=bool)),
    "sandbox.failed": ("student", dict(sandbox_id=str, error_code=str, retryable=bool)),
    "sandbox.orphaned": ("admin", dict(sandbox_id=str, error_code=str, last_error=str)),
    "sandbox.reaped": ("teacher", dict(sandbox_id=str, reason=Literal['ttl', 'heartbeat', 'orphan', 'admin'], network_reclaimed=bool)),
    "task.queued": ("admin", dict(task_id=str, task_kind=str, agent_kind=str, priority=int)),
    "task.running": ("admin", dict(task_id=str, agent_kind=str, started_at=str)),
    "task.succeeded": ("admin", dict(task_id=str, agent_kind=str, duration_ms=int)),
    "task.failed": ("admin", dict(task_id=str, agent_kind=str, error_code=str, attempts=int)),
    "task.cancelled": ("admin", dict(task_id=str, reason=str)),
    "message.created": ("student", dict(message_id=str, session_id=str, role=str, kind=str, hint_level=int | None)),
    "hint.granted": ("student", dict(hint_level=int, cooldown_seconds=int, message_id=str)),
    "policy.blocked": ("student", dict(policy_event_id=str, stage=Literal['pre'], decision=Literal['block'])),
    "policy.masked": ("teacher", dict(policy_event_id=str, stage=Literal['post'], rule_category=str)),
    "flag.captured": ("student", dict(flag_id=str, captured_at=str, session_id=str)),
    "log.submitted": ("student", dict(sim_run_id=str, session_id=str, version=int, submitted_at=str)),
    "sim.stepped": ("student", dict(sim_run_id=str, step_no=int, action_id=str, alignment=dict)),
    "sim.finished": ("student", dict(sim_run_id=str, status=str, verdict=str)),
    "artifact.created": ("student", dict(artifact_id=str, session_id=str, purpose=str)),
    "artifact.checked": ("student", dict(artifact_id=str, passed=bool, findings_count=int)),
    "artifact.rejected": ("student", dict(artifact_id=str, findings_count=int)),
    "artifact.executed": ("student", dict(artifact_id=str, exit_code=int | None, duration_ms=int)),
    "artifact.exec_failed": ("student", dict(artifact_id=str, killed_reason=str | None, exit_code=int | None)),
    "evaluation.auto_draft": ("student", dict(evaluation_id=str, practical_score=int | float | None, status=str)),
    "evaluation.missing_evidence": ("teacher", dict(evaluation_id=str, session_id=str, missing_items=list[str])),
    "evaluation.retry_requested": ("teacher", dict(evaluation_id=str, task_id=str, requested_by=str)),
    "evaluation.teacher_reviewed": ("student", dict(evaluation_id=str, version=int, revision_kind=str, weighted_total=int | float | None)),
    "evaluation.confirmed": ("student", dict(evaluation_id=str, weighted_total=int | float, version=int)),
    "report.draft": ("student", dict(report_id=str, version=int, degraded=bool)),
    "report.student_confirmed": ("teacher", dict(report_id=str, version=int)),
    "report.returned": ("student", dict(report_id=str, version=int, teacher_comment_digest=str)),
    "report.teacher_reviewed": ("student", dict(report_id=str, version=int)),
    "report.archived": ("student", dict(report_id=str, version=int, archived_at=str)),
    "profile.updated": ("student", dict(student_id=str, level=str, updated_at=str)),
    "terminal.open": ("teacher", dict(sandbox_id=str, session_id=str, terminal_session_id=str)),
    "terminal.close": ("teacher", dict(terminal_session_id=str, reason=str, duration_ms=int)),
    "blackboard.updated": ("admin", dict(session_id=str, namespace=str, keys=list[str], version=int, actor_kind=str)),
    "weight.admin_mutation": ("admin", {"scope": Literal["class", "global"], "version": int}),
    "assignment.mutation": ("admin", {"operation": Literal["create", "patch"], "changed_fields": list[str]}),
    "system.config_revision": ("admin", dict(version=int, previous=object, restored_from=int | None)),
    "system.config_updated": ("admin", dict(config_key=str, effect_scope=str, updated_by=str)),
    "user.admin_mutation": ("admin", {"operation": Literal["create", "patch", "reset_password"],
                                      "changed_fields": list[str]}),
    "class.admin_mutation": ("admin", {"operation": Literal["class_patch", "members_add", "member_remove"],
                                           "changed": bool, "student_ids": list[str]}),
    "system.reconciled": ("admin", dict(reaped_count=int, missing_count=int, adopted_count=int, orphan_networks_reclaimed=int)),
}
_SENSITIVE = compile(r'flag\{|"(?:flag|hidden|prompt|full_prompt|raw_input|raw_student_input)"\s*:', IGNORECASE)


def effect_scope(key: str) -> str:
    if key in {"sandbox.start_timeout_seconds", "sandbox.lease_ttl_seconds", "sandbox.default_limits"}:
        return "snapshot"
    if key.startswith("quota.") or key in {"sandbox.lease_max_seconds", "sandbox.heartbeat_grace_seconds"}:
        return "next_renew"
    return "immediate"


def revision_value(key: str, payload: dict):
    validate_payload_safety("system.config_revision", payload)
    value = payload["previous"]
    if key == "evaluation.web_weights":
        if not isinstance(value, list) or len(value) != 3:
            raise ValueError("Invalid weight archive")
        value = dict(zip(("flag", "alignment", "engagement"), value))
    validate_value(key, value, history=True)
    return value


def validate_payload_safety(event_type: str, payload: dict[str, object]) -> None:
    contract = EVENT_SCHEMAS.get(event_type)
    if contract is None or not payload.keys() <= contract[1].keys():
        raise ValueError("Invalid event payload fields")
    if event_type == "system.config_revision":
        version, source = payload.get("version"), payload.get("restored_from")
        if (payload.keys() != contract[1].keys() or type(version) is not int or not 1 <= version < 2**53 - 1
                or source is not None and not (type(source) is int and 1 <= source < version)):
            raise ValueError("Invalid configuration revision")
        raw = encode(payload)
    else:
        raw = dumps(payload, ensure_ascii=False, allow_nan=False)
    if _SENSITIVE.search(raw):
        raise ValueError("Sensitive event payload")
    if event_type == "assignment.mutation":
        fields, operation = payload.get("changed_fields"), payload.get("operation")
        editable = ("title", "start_at", "due_at", "grading_deadline", "max_attempts", "status")
        allowed = (*editable, "scenario_id") if operation == "create" else editable
        if (operation not in ("create", "patch") or not isinstance(fields, list) or not fields
                or any(field not in allowed for field in fields) or fields != sorted(set(fields))
                or operation == "create" and not {"scenario_id", "max_attempts", "status"} <= set(fields)):
            raise ValueError("Invalid assignment audit payload")
    if event_type == "weight.admin_mutation":
        version = payload.get("version")
        if payload.get("scope") not in ("class", "global") or type(version) is not int or version < 1:
            raise ValueError("Invalid weight audit payload")
    if event_type == "class.admin_mutation":
        ids, op = payload.get("student_ids"), payload.get("operation")
        if (payload.get("changed") is not True or not isinstance(ids, list)
                or not all(isinstance(item, str) and item for item in ids) or len(set(ids)) != len(ids)
                or not (op == "class_patch" and not ids or op == "members_add" and ids
                        or op == "member_remove" and len(ids) == 1)):
            raise ValueError("Invalid class audit payload")
    if event_type == "user.admin_mutation":
        fields, op = payload.get("changed_fields"), payload.get("operation")
        allowed = ("display_name", "email", "role", "status", "student_no")
        if (not isinstance(fields, list) or any(f not in allowed for f in fields)
                or fields != sorted(set(fields))
                or not (op == "patch" and fields or op in ("create", "reset_password") and not fields)):
            raise ValueError("Invalid user audit payload")
