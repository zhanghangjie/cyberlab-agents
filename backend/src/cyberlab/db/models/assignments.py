"""assignments（phase2 §2.2 表 7）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint("max_attempts BETWEEN 1 AND 10", name="ck_assignments_max_attempts"),
        CheckConstraint("status IN ('draft','active','closed')", name="ck_assignments_status"),
        CheckConstraint(
            "start_at IS NULL OR due_at IS NULL OR start_at < due_at",
            name="ck_assignments_window",
        ),
        Index("ix_assignments_class_status", "class_id", "status"),
        Index("ix_assignments_scenario_id", "scenario_id"),
        Index("ix_assignments_due_at", "due_at"),
        Index("ix_assignments_assigned_by", "assigned_by"),
        Index("ix_assignments_weight_config_id", "weight_config_id"),
        {"comment": "按班布置场景；max_attempts 默认 3（Q-14）"},
    )

    assignment_id: Mapped[str] = mapped_column(Text, primary_key=True)
    class_id: Mapped[str] = mapped_column(
        Text, ForeignKey("classes.class_id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(
        Text, ForeignKey("scenarios.scenario_id", ondelete="RESTRICT"), nullable=False
    )
    assigned_by: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str | None] = mapped_column(String(128), nullable=True)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    grading_deadline: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="评定截止；为空时按 due_at+7 天动态计算（grading.deadline_days）",
    )
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("3"))
    weight_config_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("weight_configs.weight_config_id", ondelete="RESTRICT"),
        nullable=True,
        comment="保留列；v1 不启用 assignment 级权重覆盖，评估只解析 class > global（A-10）",
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'draft'"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
