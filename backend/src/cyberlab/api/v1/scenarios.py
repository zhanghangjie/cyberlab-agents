"""Scenario list and detail share the authorization rules of phase2 §3.3.6."""
from fastapi import APIRouter

from cyberlab.api.middleware.errors import PlatformError
from cyberlab.api.schemas.classes import Page
from cyberlab.api.schemas.scenarios import ScenarioKind, ScenarioStatus, ScenarioView
from cyberlab.api.v1.classes import CurrentUser, Database, Limit, _after, _page
from cyberlab.common.db.repositories.scenarios import ScenariosRepository

router = APIRouter(prefix="/scenarios")


@router.get("", response_model=Page[ScenarioView])
async def list_scenarios(
    user: CurrentUser, db: Database, kind: ScenarioKind | None = None,
    status: ScenarioStatus | None = None, q: str | None = None,
    limit: Limit = 20, cursor: str | None = None,
) -> Page[ScenarioView]:
    if status is not None and user.role != "admin":
        raise PlatformError(400, "VALIDATION_ERROR", "Invalid request parameters", {"field": "status"})
    rows = await ScenariosRepository(db).list(
        user.user_id, user.role, kind=kind, status=status, q=q, after=_after(cursor), limit=limit + 1,
    )
    if rows is None:
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return _page([ScenarioView.model_validate(row) for row in rows], limit, lambda item: item.scenario_id)


@router.get("/{scenario_id}", response_model=ScenarioView)
async def get_scenario(scenario_id: str, user: CurrentUser, db: Database) -> ScenarioView:
    row = await ScenariosRepository(db).get(user.user_id, user.role, scenario_id)
    if row is None:
        if user.role == "admin":
            raise PlatformError(404, "NOT_FOUND", "Scenario not found")
        raise PlatformError(403, "FORBIDDEN", "Forbidden")
    return ScenarioView.model_validate(row)
