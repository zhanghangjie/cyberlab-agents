"""llm_calls（phase2 §2.2 表 12）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class LlmCall(Base):
    __tablename__ = "llm_calls"
    __table_args__ = (
        CheckConstraint("tier IN ('fast','standard','strong')", name="ck_llm_calls_tier"),
        CheckConstraint("tokens_in >= 0 AND tokens_out >= 0", name="ck_llm_calls_tokens"),
        CheckConstraint("latency_ms >= 0", name="ck_llm_calls_latency"),
        CheckConstraint(
            "task_id IS NOT NULL OR session_id IS NOT NULL", name="ck_llm_calls_context"
        ),
        Index("ix_llm_calls_task_id", "task_id"),
        Index("ix_llm_calls_session_created", "session_id", "created_at"),
        Index("ix_llm_calls_model_created", "model", "created_at"),
        {"comment": "每次 LLM 调用记账；同步路径 task_id 空、session_id 必填；预算按 session 聚合"},
    )

    call_id: Mapped[str] = mapped_column(Text, primary_key=True)
    task_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("agent_tasks.task_id", ondelete="RESTRICT"), nullable=True
    )
    session_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("sessions.session_id", ondelete="RESTRICT"),
        nullable=True,
        comment="会话级预算聚合键；无会话系统调用单独限额（A-04/§5.2）",
    )
    tier: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(Text, nullable=False)
    tokens_in: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    tokens_out: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    success: Mapped[bool] = mapped_column(Boolean, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
