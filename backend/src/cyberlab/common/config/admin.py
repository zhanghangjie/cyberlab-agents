"""Transactional configuration administration (phase2 §§3.3.5, 3.8.5)."""
import re

from fastapi import BackgroundTasks, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.v1.admin_users import lock_and_recheck
from cyberlab.common.config import CONFIG_SPEC
from cyberlab.common.config.codec import encode
from cyberlab.common.config.validation import (
    InvalidConfig, InvalidRequest, parse_body, related_keys, validate_changes,
)
from cyberlab.common.db.repositories import system_config as repo
from cyberlab.common.db.repositories.classes import ClassesRepository
from cyberlab.db.models.events import Event
from cyberlab.domain.auth.models import UserView
from cyberlab.events import bus
from cyberlab.events.store import append_event
from cyberlab.events.types import effect_scope

HEADER = "X-Config-Versions"
_MAX = 2**53 - 1


def invalid_request():
    return PlatformError(400, "VALIDATION_ERROR", "Invalid configuration request")


def invalid_value():
    return PlatformError(422, "INVALID_CONFIG_VALUE", "Invalid configuration value")


def conflict():
    return PlatformError(409, "CONFLICT", "Configuration changed or unavailable")


async def body(request: Request, fields: set[str]) -> dict:
    if "idempotency-key" in request.headers:
        raise invalid_request()
    try:
        return parse_body(await request.body(), fields)
    except InvalidRequest:
        raise invalid_request() from None
    except InvalidConfig:
        raise invalid_value() from None


def response(data, rows: dict[str, repo.Entry]) -> Response:
    versions = ",".join(f"{key}={rows[key].version}" for key in sorted(rows))
    return Response(encode(data), media_type="application/json",
                    headers={HEADER: versions, "Cache-Control": "no-store"})


def _expected(request: Request, keys: set[str]) -> dict[str, int]:
    headers = request.headers.getlist(HEADER)
    if len(headers) != 1 or "idempotency-key" in request.headers:
        raise invalid_request()
    versions = {}
    for item in headers[0].split(","):
        key, _, number = item.strip(" ").partition("=")
        if (key not in CONFIG_SPEC or key in versions or not re.fullmatch("[1-9][0-9]{0,15}", number)
                or int(number) > _MAX):
            raise invalid_request()
        versions[key] = int(number)
    if not keys <= versions.keys():
        raise invalid_request()
    return versions


async def read(db: AsyncSession, keys: set[str]) -> dict[str, repo.Entry]:
    if not keys <= CONFIG_SPEC.keys():
        raise PlatformError(404, "NOT_FOUND", "Unknown configuration")
    try:
        return await repo.snapshot(db, related_keys(keys))
    except repo.ConfigConflict:
        raise conflict() from None


async def _save(db, actor_id, key, row, value, restore):
    stamp = await repo.update(db, key, value, actor_id)
    previous = row.value
    if key == "evaluation.web_weights":
        previous = [previous[name] for name in ("flag", "alignment", "engagement")]
    revision = dict(version=row.version, previous=previous, restored_from=restore)
    audit = dict(config_key=key, effect_scope=effect_scope(key), updated_by=actor_id)
    sequences = []
    for kind, payload in (("system.config_revision", revision), ("system.config_updated", audit)):
        event = Event(event_id=ClassesRepository.new_id("evt_"), event_type=kind, actor_id=actor_id,
                      aggregate_type="system_config", aggregate_id=key, visibility="admin",
                      payload_json=payload, created_at=stamp)
        sequences.append(await append_event(db, event))
    return sequences


async def write(db: AsyncSession, request: Request, actor: UserView, tasks: BackgroundTasks,
                changes: dict, *, restore: int | None = None) -> dict[str, repo.Entry]:
    """Caller owns the function-scoped transaction and preauthorizes admin access."""
    keys = related_keys(changes)
    if not keys <= CONFIG_SPEC.keys():
        raise PlatformError(404, "NOT_FOUND", "Unknown configuration")
    versions = _expected(request, keys)
    await repo.lock_keys(db, keys)
    await lock_and_recheck(request, db, actor)
    rows = await read(db, keys)
    if any(row.version != versions[key] or row.version >= _MAX for key, row in rows.items()):
        raise conflict()
    if restore is not None:
        if type(restore) is not int or restore <= 0 or len(changes) != 1:
            raise invalid_request()
        key = next(iter(changes))
        if restore >= rows[key].version:
            raise PlatformError(404, "NOT_FOUND", "Unknown configuration revision")
        changes = {key: rows[key].history[restore - 1]}
    try:
        validate_changes({k: row.value for k, row in rows.items()} | changes)
        encode(changes)  # Reject numbers beyond JSONB precision before any write.
    except InvalidConfig:
        raise invalid_value() from None
    sequences = []
    for key in sorted(changes):
        if restore is not None or changes[key] != rows[key].value:
            sequences.extend(await _save(db, actor.user_id, key, rows[key], changes[key], restore))
    result = await read(db, keys) if sequences else rows
    for seq in sequences:
        tasks.add_task(bus.notify_committed, seq)
    return result
