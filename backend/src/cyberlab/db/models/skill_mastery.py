"""skill_mastery（phase2 §2.2 表 23）。"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SkillMastery(Base):
    __tablename__ = "skill_mastery"
    __table_args__ = (
        CheckConstraint(
            "level IN ('novice','beginner','intermediate','advanced','expert')",
            name="ck_skill_mastery_level",
        ),
        CheckConstraint("elo >= 0", name="ck_skill_mastery_elo"),
        CheckConstraint(
            "attempts >= 0 AND successes >= 0 AND hint_assisted_count >= 0",
            name="ck_skill_mastery_counts",
        ),
        Index("ux_skill_mastery_student_skill", "student_id", "skill_id", unique=True),
        Index("ix_skill_mastery_skill_id", "skill_id"),
        Index("ix_skill_mastery_student_elo", "student_id", "elo"),
        {"comment": "Elo 掌握度；提示解出降权；profile 幂等更新（A-03）"},
    )

    mastery_id: Mapped[str] = mapped_column(Text, primary_key=True)
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    skill_id: Mapped[str] = mapped_column(
        Text, ForeignKey("skills.skill_id", ondelete="RESTRICT"), nullable=False
    )
    elo: Mapped[Decimal] = mapped_column(
        Numeric(7, 2), nullable=False, server_default=text("1500.00")
    )
    level: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'novice'"))
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    successes: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    hint_assisted_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
