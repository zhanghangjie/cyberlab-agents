"""session_contexts（phase2 §2.2 表 13）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SessionContext(Base):
    __tablename__ = "session_contexts"
    __table_args__ = (
        CheckConstraint("version >= 0", name="ck_session_contexts_version"),
        {"comment": "会话级黑板；version 乐观锁；按 agent_kind 命名空间写权限（§5.12）"},
    )

    session_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("sessions.session_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    data_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="命名空间根键：session/tutor/simulation/coder/evaluator/reporter/profile；禁止隐藏答案",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
