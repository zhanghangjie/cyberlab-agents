"""Assignment write locks and readback (phase2 §3.3.6)."""
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.scenarios import Scenario
from cyberlab.db.models.users import User


async def lock_resources(db: AsyncSession, actor_id: str, *, class_id: str | None = None,
                         assignment_id: str | None = None, scenario_id: str | None = None):
    """Locate first, then lock class, actor, assignment and scenario in that order."""
    if assignment_id is not None:
        class_id = None if "\0" in assignment_id else await db.scalar(
            select(Assignment.class_id).where(Assignment.assignment_id == assignment_id)
        )
    if class_id is None or "\0" in class_id:
        return None
    locked = await db.scalar(select(Class.class_id).where(Class.class_id == class_id).with_for_update(read=True))
    if locked is None:
        return None
    await db.scalar(select(User.user_id).where(User.user_id == actor_id).with_for_update(read=True))
    if assignment_id is not None:
        scenario_id = await db.scalar(select(Assignment.scenario_id).where(
            Assignment.class_id == class_id, Assignment.assignment_id == assignment_id,
        ).with_for_update())
        if scenario_id is None:
            return None
    if scenario_id is not None and "\0" not in scenario_id:
        scenario_id = await db.scalar(select(Scenario.scenario_id).where(Scenario.scenario_id == scenario_id)
                                      .with_for_update(read=True))
    # Force authentication and ownership checks to read fresh state after any waits.
    db.expire_all()
    group = await db.get(Class, class_id, populate_existing=True)
    assignment = None
    if assignment_id is not None:
        assignment = await db.scalar(select(Assignment).where(
            Assignment.class_id == class_id, Assignment.assignment_id == assignment_id,
        ).execution_options(populate_existing=True))
        if assignment is None or assignment.scenario_id != scenario_id:
            return None
    published = False
    if scenario_id is not None and "\0" not in scenario_id:
        published = await db.scalar(select(Scenario.status).where(Scenario.scenario_id == scenario_id)) == "published"
    return group, assignment, published


async def database_time(db: AsyncSession):
    return await db.scalar(select(func.clock_timestamp()))
