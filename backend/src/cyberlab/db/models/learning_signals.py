"""learning_signals（phase2 §2.2 表 19）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class LearningSignal(Base):
    __tablename__ = "learning_signals"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('question_topic','hint_used','sim_outcome','code_check','flag_capture')",
            name="ck_learning_signals_kind",
        ),
        Index("ix_learning_signals_student_processed", "student_id", "processed"),
        Index("ix_learning_signals_session_id", "session_id"),
        Index(
            "ux_learning_signals_dedupe",
            "dedupe_key",
            unique=True,
            postgresql_where=text("dedupe_key IS NOT NULL"),
        ),
        {"comment": "学习信号；profile 消费后 processed；dedupe_key={session_id}:{skill_id}:elo 防重复加分"},
    )

    signal_id: Mapped[str] = mapped_column(Text, primary_key=True)
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    session_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=True
    )
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    dedupe_key: Mapped[str | None] = mapped_column(
        String(160),
        nullable=True,
        comment="Elo 幂等键；同 session+skill 至多一次更新（A-03/§5.10）",
    )
    processed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
