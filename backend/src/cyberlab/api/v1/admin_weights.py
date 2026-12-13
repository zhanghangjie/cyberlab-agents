"""Administrator global weights (phase2 §3.3.4)."""
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.weights import WeightConfigUpsert, WeightConfigView
from cyberlab.api.v1.admin_users import lock_and_recheck, require_admin
from cyberlab.api.v1.classes import Database, _reject_idempotency_key, read_weights, save_weights
from cyberlab.common.db.repositories.weight_configs import WeightConfigsRepository
from cyberlab.domain.auth.models import UserView

router = APIRouter(prefix="/admin/weights")


@router.get("/global", dependencies=[Depends(require_admin)])
async def get_global_weights(db: Database) -> WeightConfigView:
    return await read_weights(db, None)


async def _global_editor(request: Request, db: Database, actor: Annotated[UserView, Depends(require_admin)]) -> UserView:
    if not await WeightConfigsRepository(db).lock_global():
        raise PlatformError(409, "CONFLICT", "Global weights unavailable")
    await lock_and_recheck(request, db, actor)
    _reject_idempotency_key(request)
    return actor


@router.put("/global")
async def put_global_weights(request: Request, body: WeightConfigUpsert, db: Database,
                             actor: Annotated[UserView, Depends(_global_editor)], tasks: BackgroundTasks) -> WeightConfigView:
    return await save_weights(request, body, db, actor, tasks, None)
