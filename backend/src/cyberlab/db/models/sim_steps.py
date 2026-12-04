"""sim_steps（phase2 §2.2 表 17）。"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Numeric, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SimStep(Base):
    __tablename__ = "sim_steps"
    __table_args__ = (
        CheckConstraint("actor IN ('student','npc')", name="ck_sim_steps_actor"),
        CheckConstraint("step_no >= 1", name="ck_sim_steps_step_no"),
        Index("ux_sim_steps_run_step", "sim_run_id", "step_no", unique=True),
        {"comment": "推演步骤；学生可见结果按 visibility 裁剪；log_analysis 不使用"},
    )

    step_id: Mapped[str] = mapped_column(Text, primary_key=True)
    sim_run_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sim_runs.sim_run_id", ondelete="RESTRICT"), nullable=False
    )
    step_no: Mapped[int] = mapped_column(Integer, nullable=False)
    actor: Mapped[str] = mapped_column(Text, nullable=False)
    action_id: Mapped[str] = mapped_column(Text, nullable=False)
    result_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    score_delta: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
