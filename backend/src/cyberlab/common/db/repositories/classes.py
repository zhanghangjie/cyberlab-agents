"""Database-scoped reads for classes and their members."""

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.class_members import ClassMember
from cyberlab.db.models.classes import Class
from cyberlab.db.models.users import User


class ClassesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _visible(self, user_id: str, role: str):
        statement = select(Class)
        if role == "teacher":
            return statement.where(Class.teacher_id == user_id)
        if role == "student":
            membership = select(ClassMember.class_id).where(
                ClassMember.class_id == Class.class_id, ClassMember.student_id == user_id,
                ClassMember.status == "active",
            )
            return statement.where(membership.exists())
        return statement.where(role == "admin")

    async def get(self, user_id: str, role: str, class_id: str) -> Class | None:
        if "\0" in class_id:
            return None
        return await self.session.scalar(self._visible(user_id, role).where(Class.class_id == class_id))

    async def list(self, user_id: str, role: str, status: str | None, after: str | None, limit: int):
        statement = self._visible(user_id, role)
        if status is not None:
            statement = statement.where(Class.status == status)
        if after is not None:
            statement = statement.where(Class.class_id > after)
        return (await self.session.scalars(statement.order_by(Class.class_id).limit(limit))).all()

    async def members(self, class_id: str, status: str, q: str | None, after: str | None, limit: int):
        member = ClassMember
        statement = select(member.class_id, member.student_id, User.student_no, User.display_name,
                           member.status, member.joined_at, member.removed_at).join(User, User.user_id == member.student_id)
        statement = statement.where(member.class_id == class_id, member.status == status)
        if q:
            matches = or_(User.student_no.icontains(q, autoescape=True), User.display_name.icontains(q, autoescape=True))
            statement = statement.where(False if "\0" in q else matches)
        if after is not None:
            statement = statement.where(member.student_id > after)
        return (await self.session.execute(statement.order_by(member.student_id).limit(limit))).mappings().all()
