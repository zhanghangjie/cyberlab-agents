"""sessions（phase2 §2.2 表 8）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        CheckConstraint(
            "status IN ('provisioning','active','completing','completed','aborted','failed')",
            name="ck_sessions_status",
        ),
        CheckConstraint(
            "end_reason IS NULL OR end_reason IN "
            "('student_end','give_up','heartbeat_timeout','ttl_expired','sandbox_failed','admin_reap')",
            name="ck_sessions_end_reason",
        ),
        CheckConstraint("scenario_version >= 1", name="ck_sessions_scenario_version"),
        CheckConstraint("attempt_no >= 1", name="ck_sessions_attempt_no"),
        Index("ix_sessions_student_created", "student_id", text("created_at DESC")),
        Index("ix_sessions_status", "status"),
        Index("ix_sessions_assignment_id", "assignment_id"),
        Index("ix_sessions_class_id", "class_id"),
        Index("ix_sessions_scenario_id", "scenario_id"),
        Index("ux_sessions_attempt", "student_id", "assignment_id", "attempt_no", unique=True),
        Index("ux_sessions_student_request", "student_id", "client_request_digest", unique=True),
        Index(
            "ix_sessions_status_heartbeat",
            "status",
            "last_heartbeat_at",
            postgresql_where=text("status IN ('provisioning','active','completing')"),
        ),
        {"comment": "一次实验尝试；v1 必须绑定 assignment_id，无自由练习（C-07）"},
    )

    session_id: Mapped[str] = mapped_column(Text, primary_key=True)
    client_request_digest: Mapped[str | None] = mapped_column(String(64), nullable=True)
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    class_id: Mapped[str] = mapped_column(
        Text, ForeignKey("classes.class_id", ondelete="RESTRICT"), nullable=False
    )
    assignment_id: Mapped[str] = mapped_column(
        Text, ForeignKey("assignments.assignment_id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(
        Text, ForeignKey("scenarios.scenario_id", ondelete="RESTRICT"), nullable=False
    )
    scenario_version: Mapped[int] = mapped_column(Integer, nullable=False)
    attempt_no: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        server_default=text("1"),
        comment="事务内 max+1 分配；唯一冲突返回 409；aborted 不消耗尝试但号仍递增",
    )
    status: Mapped[str] = mapped_column(Text, nullable=False)
    end_reason: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="结束原因；give_up/student_end 计消耗，heartbeat/ttl/sandbox_failed 不计（C-05）",
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    flag_digest: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment='多 flag 摘要 {"flag_id":"sha256hex"}；不存明文；智能体不可见（B-04）',
    )
    score_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
