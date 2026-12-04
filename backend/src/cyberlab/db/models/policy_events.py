"""policy_events（phase2 §2.2 表 14）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class PolicyEvent(Base):
    __tablename__ = "policy_events"
    __table_args__ = (
        CheckConstraint("stage IN ('pre','post')", name="ck_policy_events_stage"),
        CheckConstraint(
            "decision IN ('block','mask','allow')", name="ck_policy_events_decision"
        ),
        Index("ix_policy_events_session_id", "session_id"),
        Index("ix_policy_events_student_created", "student_id", "created_at"),
        {"comment": "PolicyGuard/DataSanitizer 留痕；只存摘要；allow 也记录但过程扣分不计"},
    )

    policy_event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=True
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    stage: Mapped[str] = mapped_column(Text, nullable=False)
    rule_id: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[str] = mapped_column(Text, nullable=False)
    input_digest: Mapped[str] = mapped_column(
        Text, nullable=False, comment="输入摘要（HMAC/SHA-256），不可逆；不存原文"
    )
    detail_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
