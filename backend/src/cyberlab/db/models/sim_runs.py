"""sim_runs（phase2 §2.2 表 16）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SimRun(Base):
    __tablename__ = "sim_runs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running','won','lost','timeout','submitted')",
            name="ck_sim_runs_status",
        ),
        Index("ix_sim_runs_session_id", "session_id"),
        Index("ix_sim_runs_scenario_id", "scenario_id"),
        {"comment": "web_attack 推演运行；log_analysis 每次会话一行承载提交（A-07）"},
    )

    sim_run_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(
        Text, ForeignKey("scenarios.scenario_id", ondelete="RESTRICT"), nullable=False
    )
    seed: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="随机化种子；log_analysis 用于数据集噪声，per student/session 不同",
    )
    state_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="web: 推演状态；log: {dataset_id,randomization_seed,submission{version,items},submitted_at}；禁止整包下发",
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'running'"))
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
