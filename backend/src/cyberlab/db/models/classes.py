"""classes（phase2 §2.2 表 3）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Class(Base):
    __tablename__ = "classes"
    __table_args__ = (
        CheckConstraint("status IN ('active','archived')", name="ck_classes_status"),
        Index("ix_classes_teacher_id", "teacher_id"),
        Index("ix_classes_status", "status"),
        {"comment": "班级；教师建班，作业与权重按班隔离"},
    )

    class_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    teacher_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=False,
    )
    term: Mapped[str | None] = mapped_column(String(32), nullable=True)
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
