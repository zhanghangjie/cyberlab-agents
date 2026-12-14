"""Administrative quotas (US-018, phase2 §3.3.5)."""
from fastapi import APIRouter, BackgroundTasks, Depends, Request, Response

from cyberlab.api.schemas.quotas import QuotaConfig
from cyberlab.api.v1.admin_users import Admin, require_admin
from cyberlab.api.v1.classes import Database
from cyberlab.common.config import admin
from cyberlab.domain.quotas import service

router = APIRouter(prefix="/admin/quotas")
_VERSION_HEADER = {"required": True, "schema": {"type": "string"}}
_RESPONSES = {
    200: {"headers": {admin.HEADER: _VERSION_HEADER}},
    403: {"description": "Forbidden"},
    409: {"description": "Version conflict or invalid history"},
}


@router.get("", response_model=QuotaConfig, responses=_RESPONSES, dependencies=[Depends(require_admin)])
async def get_quotas(db: Database) -> Response:
    rows = await admin.read(db, service.KEYS)
    return admin.response(service.from_settings(rows), rows)


@router.put("", response_model=QuotaConfig, openapi_extra={
    "parameters": [{"name": admin.HEADER, "in": "header", **_VERSION_HEADER}],
    "requestBody": {"required": True, "content": {
        "application/json": {"schema": QuotaConfig.model_json_schema()}}},
}, responses={
    **_RESPONSES, 400: {"description": "Invalid request"}, 422: {"description": "Invalid configuration"},
})
async def put_quotas(request: Request, db: Database, actor: Admin, tasks: BackgroundTasks) -> Response:
    # Parse the original JSON to preserve duplicate keys and exact decimal numbers.
    values = await admin.body(request, set(QuotaConfig.model_fields))
    rows = await admin.write(db, request, actor, tasks, service.to_settings(values))
    return admin.response(service.from_settings(rows), rows)
