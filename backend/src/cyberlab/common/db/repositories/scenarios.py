"""Scenario access and public projection (phase2 §3.3.6)."""
from sqlalchemy import and_, null, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.common.db.repositories.classes import open_assignment, student_class_access
from cyberlab.db.models.assignments import Assignment
from cyberlab.db.models.classes import Class
from cyberlab.db.models.scenarios import Scenario
from cyberlab.db.models.users import User


class ScenariosRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _read(self, user_id: str, role: str, *, scenario_id: str | None = None,
                    kind: str | None = None, status: str | None = None, q: str | None = None,
                    after: str | None = None, limit: int = 20):
        if role not in {"teacher", "student", "admin"} or "\0" in user_id:
            return None
        scope = []
        assigned = select(Assignment.assignment_id).where(Assignment.scenario_id == Scenario.scenario_id)
        if role == "student":
            eligible = assigned.join(Class, Class.class_id == Assignment.class_id).where(
                student_class_access(user_id), open_assignment(),
            )
            scope.append(eligible.exists())
        elif role == "teacher":
            scope.append(Scenario.status == "published")
        elif scenario_id is None:
            scope.extend([Scenario.status == "published", assigned.exists()])

        for column, value in ((Scenario.scenario_id, scenario_id), (Scenario.kind, kind), (Scenario.status, status)):
            if value is not None:
                scope.append(False if "\0" in value else column == value)
        if q:
            scope.append(False if "\0" in q else or_(
                Scenario.name.icontains(q, autoescape=True), Scenario.code.icontains(q, autoescape=True),
            ))
        if after is not None:
            scope.append(False if "\0" in after else Scenario.scenario_id > after)

        # Preserve the authorized user on an empty page. Never load the full spec.
        image = null() if role == "student" else Scenario.image_ref
        statement = (
            select(Scenario.scenario_id, Scenario.code, Scenario.name, Scenario.kind,
                   Scenario.version, Scenario.status, Scenario.spec_json["public"].label("public_spec"),
                   Scenario.target_skills, image.label("image_ref"), Scenario.created_at, Scenario.updated_at)
            .select_from(User)
            .outerjoin(Scenario, and_(*scope))
            .where(User.user_id == user_id, User.role == role, User.status == "active")
            .order_by(Scenario.scenario_id)
            .limit(limit)
        )
        rows = (await self.session.execute(statement)).mappings().all()
        if not rows:
            return None
        return [row for row in rows if row.scenario_id is not None]

    async def list(self, user_id: str, role: str, *, kind: str | None = None, status: str | None = None,
                   q: str | None = None, after: str | None = None, limit: int = 20):
        return await self._read(user_id, role, kind=kind, status=status, q=q, after=after, limit=limit)

    async def get(self, user_id: str, role: str, scenario_id: str):
        rows = await self._read(user_id, role, scenario_id=scenario_id, limit=1)
        return rows[0] if rows else None
