"""class_members（phase2 §2.2 表 4）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class ClassMember(Base):
    __tablename__ = "class_members"
    __table_args__ = (
        CheckConstraint("status IN ('active','removed')", name="ck_class_members_status"),
        Index("ix_class_members_student_status", "student_id", "status"),
        {"comment": "班级成员；联合主键，移除用状态而非删除"},
    )

    class_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("classes.class_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    student_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
