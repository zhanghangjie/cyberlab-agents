"""agent_tasks（phase2 §2.2 表 11）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class AgentTask(Base):
    __tablename__ = "agent_tasks"
    __table_args__ = (
        CheckConstraint(
            "agent_kind IN ('profile','tutor','simulation','coder','evaluator','reporter','sandbox')",
            name="ck_agent_tasks_agent_kind",
        ),
        CheckConstraint(
            "task_kind IN ('sandbox_provision','sandbox_destroy','agent_run','report_draft','profile_refresh')",
            name="ck_agent_tasks_task_kind",
        ),
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed','cancelled')",
            name="ck_agent_tasks_status",
        ),
        CheckConstraint("priority BETWEEN 0 AND 9", name="ck_agent_tasks_priority"),
        CheckConstraint("attempts BETWEEN 0 AND 3", name="ck_agent_tasks_attempts"),
        CheckConstraint("timeout_seconds > 0", name="ck_agent_tasks_timeout"),
        Index(
            "ux_agent_tasks_idempotency", "requester_id", "idempotency_key", unique=True
        ),
        Index("ix_agent_tasks_queue", "status", "priority", "created_at"),
        Index("ix_agent_tasks_session_agent", "session_id", "agent_kind"),
        Index("ix_agent_tasks_status_started", "status", "started_at"),
        {"comment": "Dispatcher 任务表；默认实现参数见 §5.5（D-06）"},
    )

    task_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=True
    )
    requester_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    agent_kind: Mapped[str] = mapped_column(Text, nullable=False)
    task_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[int] = mapped_column(
        SmallInteger, nullable=False, server_default=text("5")
    )
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("2")
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    input_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, comment="M-01 payload；禁止 flag/hidden 原文"
    )
    output_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
