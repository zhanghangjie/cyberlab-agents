"""messages（phase2 §2.2 表 15）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("role IN ('student','tutor','system')", name="ck_messages_role"),
        CheckConstraint(
            "kind IN ('normal','hint','refusal','degraded')", name="ck_messages_kind"
        ),
        CheckConstraint(
            "hint_level IS NULL OR hint_level BETWEEN 1 AND 3",
            name="ck_messages_hint_level",
        ),
        Index("ix_messages_session_created", "session_id", "created_at"),
        Index("ix_messages_policy_event_id", "policy_event_id"),
        {"comment": "对话消息；内容禁止 hidden/flag 原文"},
    )

    message_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    role: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    hint_level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    policy_event_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("policy_events.policy_event_id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
