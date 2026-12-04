"""sandbox_sessions（phase2 §2.2 表 9）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SandboxSession(Base):
    __tablename__ = "sandbox_sessions"
    __table_args__ = (
        CheckConstraint("sandbox_kind IN ('range','code_exec')", name="ck_sandbox_sessions_kind"),
        CheckConstraint(
            "state IN ('provisioning','ready','running','stopping','destroyed','failed','orphaned')",
            name="ck_sandbox_sessions_state",
        ),
        Index(
            "ux_sandbox_sessions_session_range",
            "session_id",
            unique=True,
            postgresql_where=text("sandbox_kind = 'range'"),
        ),
        Index(
            "ux_sandbox_sessions_session_code_exec",
            "session_id",
            unique=True,
            postgresql_where=text("sandbox_kind = 'code_exec'"),
        ),
        Index("ux_sandbox_sessions_container_id", "container_id", unique=True),
        Index("ix_sandbox_sessions_state", "state"),
        Index(
            "ix_sandbox_sessions_lease_expires",
            "lease_expires_at",
            postgresql_where=text("state <> 'destroyed' AND lease_expires_at IS NOT NULL"),
        ),
        Index("ix_sandbox_sessions_student_id", "student_id"),
        Index("ix_sandbox_sessions_scenario_id", "scenario_id"),
        {"comment": "沙箱台账；range 每会话一行，code_exec 每会话一行复用（C-03/C-08）"},
    )

    sandbox_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    sandbox_kind: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'range'")
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    scenario_id: Mapped[str] = mapped_column(
        Text, ForeignKey("scenarios.scenario_id", ondelete="RESTRICT"), nullable=False
    )
    container_id: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="code_exec 每次执行替换为新容器 ID；行不新增（C-08）",
    )
    state: Mapped[str] = mapped_column(Text, nullable=False)
    image_ref: Mapped[str] = mapped_column(Text, nullable=False)
    network_name: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="range=range_internal_{sandbox_id}（每会话独立）；code_exec=none（A-05）",
    )
    endpoint_json: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment='{"scheme":"ws|http","host":"","port":0,"path":""}，M-02 契约',
    )
    lease_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    destroyed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    labels_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
