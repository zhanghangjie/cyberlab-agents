"""Database-scoped access to classes and their members."""

from __future__ import annotations

from datetime import UTC, datetime
from secrets import randbits
from time import time_ns

from sqlalchemy import Text, any_, bindparam, or_, select
from sqlalchemy.dialects.postgresql import ARRAY, insert
from sqlalchemy.exc import DBAPIError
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

    @staticmethod
    def new_id(prefix: str) -> str:
        # ULID combines 48 bits of Unix milliseconds with 80 random bits.
        value = ((time_ns() // 1_000_000) << 80) | randbits(80)
        return prefix + "".join(_ULID_ALPHABET[(value >> (5 * index)) & 31] for index in range(25, -1, -1))

    async def create(self, teacher_id: str, name: str, term: str | None) -> Class:
        row = Class(class_id=self.new_id("cls_"), teacher_id=teacher_id, name=name, term=term)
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

    async def members(self, class_id: str, status: str, q: str | None, after: str | None, limit: int, *, targets=None):
        member = ClassMember
        statement = select(member.class_id, member.student_id, User.student_no, User.display_name,
                           member.status, member.joined_at, member.removed_at).join(User, User.user_id == member.student_id)
        statement = statement.where(member.class_id == class_id, member.status == status)
        if targets is not None:
            statement = statement.where(member.student_id == targets)
        if q:
            matches = or_(User.student_no.icontains(q, autoescape=True), User.display_name.icontains(q, autoescape=True))
            statement = statement.where(False if "\0" in q else matches)
        if after is not None:
            statement = statement.where(member.student_id > after)
        return (await self.session.execute(statement.order_by(member.student_id).limit(limit))).mappings().all()

    async def add_members(self, class_id: str, ids: list[str]):
        if len(set(ids)) != len(ids) or any("\0" in key for key in ids):
            return None
        targets = any_(bindparam("student_ids", ids, type_=ARRAY(Text)))
        students = select(User.user_id).where(
            User.user_id == targets, User.role == "student", User.status == "active",
        ).with_for_update(read=True)
        if len((await self.session.scalars(students)).all()) != len(ids):
            return None
        # The caller holds the class lock until commit, including for absent members.
        members = select(ClassMember).where(ClassMember.class_id == class_id, ClassMember.student_id == targets)
        existing = {row.student_id: row for row in await self.session.scalars(members)}
        changed = [key for key in ids if key not in existing or existing[key].status == "removed"]
        for key in changed:
            row = existing.get(key)
            if row is None:
                self.session.add(ClassMember(class_id=class_id, student_id=key))
            elif row.status == "removed":
                row.status, row.removed_at = "active", None
        await self.session.flush()
        return changed, await self.members(class_id, "active", None, None, len(ids), targets=targets)

    async def remove_member(self, class_id: str, student_id: str) -> bool | None:
        if "\0" in student_id:
            return None
        row = await self.session.get(ClassMember, (class_id, student_id))
        if row is None:
            return None
        if row.status == "active":
            row.status, row.removed_at = "removed", datetime.now(UTC)
            await self.session.flush()
            return True
        return False

    async def import_accounts(self, student_numbers, usernames):
        query = select(User).where(or_(
            User.student_no.in_(student_numbers), User.username.in_(usernames),
        )).with_for_update(read=True)
        return (await self.session.scalars(query)).all()

    async def insert_student(self, row, password_hash: str) -> str | None:
        statement = insert(User).values(
            user_id=self.new_id("usr_"), student_no=row.student_no, username=row.username,
            display_name=row.display_name, email=row.email, role="student",
            password_hash=password_hash, must_change_password=True,
        ).on_conflict_do_nothing().returning(User.user_id)

        return await self.session.scalar(statement)

    async def insert_students(self, rows, hashes):
        async def insert_all():
            return [await self.insert_student(r, h) for r, h in zip(rows, hashes, strict=True)]

        try:
            async with self.session.begin_nested():
                return await insert_all()
        except DBAPIError as exc:
            # Release earlier unique keys before retrying overlapping batches once.
            if getattr(exc.orig, "sqlstate", None) != "40P01":
                raise
            return await insert_all()
