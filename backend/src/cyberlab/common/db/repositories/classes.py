"""Database-scoped access to classes and their members."""

from secrets import randbits
from time import time_ns

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from cyberlab.db.models.class_members import ClassMember
from cyberlab.db.models.classes import Class
from cyberlab.db.models.users import User


_ULID_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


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

    async def get(self, user_id: str, role: str, class_id: str, *, for_update: bool = False) -> Class | None:
        if "\0" in class_id:
            return None
        statement = self._visible(user_id, role).where(Class.class_id == class_id)
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def create(self, teacher_id: str, name: str, term: str | None) -> Class:
        # ULID combines 48 bits of Unix milliseconds with 80 random bits.
        value = ((time_ns() // 1_000_000) << 80) | randbits(80)
        ulid = "".join(_ULID_ALPHABET[(value >> (5 * index)) & 31] for index in range(25, -1, -1))
        row = Class(class_id=f"cls_{ulid}", teacher_id=teacher_id, name=name, term=term)
        self.session.add(row)
        await self.session.flush()
        return row

    async def patch(self, row: Class, changes: dict[str, str | None]) -> Class:
        for field, value in changes.items():
            setattr(row, field, value)
        await self.session.flush()
        return row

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
