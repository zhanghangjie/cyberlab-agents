"""Versioned settings and restoration from permanent revisions (§3.3.5)."""
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response
from pydantic import ValidationError

from cyberlab.api.schemas.system_config import (
    SystemConfigEntryView, SystemConfigRestoreRequest, SystemConfigUpdateRequest,
)
from cyberlab.api.v1.admin_users import Admin, require_admin
from cyberlab.api.v1.classes import Database
from cyberlab.common.config import CONFIG_SPEC, admin
from cyberlab.events.types import effect_scope

router = APIRouter(prefix="/admin/system-config")
_HEADER = {"required": True, "schema": {"type": "string"}}
_READ = {
    200: {"headers": {admin.HEADER: _HEADER}},
    403: {"description": "Forbidden"},
    409: {"description": "Version conflict or invalid history"},
}
_HISTORY = {**_READ, 404: {"description": "Unknown configuration or revision"}}
_WRITE = {**_HISTORY, 400: {"description": "Invalid request"}, 422: {"description": "Invalid configuration"}}


def _request(model):
    return {
        "parameters": [{"name": admin.HEADER, "in": "header", **_HEADER}],
        "requestBody": {"required": True, "content": {"application/json": {"schema": model.model_json_schema()}}},
    }


def _entry(key, row):
    # Leave the original decimal value intact for the shared exact response encoder.
    return dict(config_key=key, config_json=row.value, effect_scope=effect_scope(key),
                updated_by=row.updated_by, updated_at=row.updated_at.isoformat())


@router.get("", dependencies=[Depends(require_admin)], response_model=list[SystemConfigEntryView], responses=_READ)
async def list_settings(db: Database) -> Response:
    rows = await admin.read(db, set(CONFIG_SPEC))
    return admin.response([_entry(key, rows[key]) for key in sorted(rows)], rows)


@router.get("/{config_key}/history", dependencies=[Depends(require_admin)], response_model=list[int], responses=_HISTORY)
async def history(config_key: str, db: Database) -> Response:
    rows = await admin.read(db, {config_key})
    return admin.response(list(range(rows[config_key].version - 1, 0, -1)), rows)


@router.put("/{config_key}", response_model=SystemConfigEntryView,
            openapi_extra=_request(SystemConfigUpdateRequest), responses=_WRITE)
async def update(config_key: str, request: Request, db: Database, actor: Admin, tasks: BackgroundTasks) -> Response:
    data = await admin.body(request, {"config_json"})
    rows = await admin.write(db, request, actor, tasks, {config_key: data["config_json"]})
    return admin.response(_entry(config_key, rows[config_key]), rows)


@router.post("/{config_key}/restore", response_model=SystemConfigEntryView,
             openapi_extra=_request(SystemConfigRestoreRequest), responses=_WRITE)
async def restore(config_key: str, request: Request, db: Database, actor: Admin, tasks: BackgroundTasks) -> Response:
    try:
        target = SystemConfigRestoreRequest.model_validate(await admin.body(request, {"version"}))
    except ValidationError:
        raise admin.invalid_request() from None
    rows = await admin.write(db, request, actor, tasks, {config_key: None}, restore=target.version)
    return admin.response(_entry(config_key, rows[config_key]), rows)
