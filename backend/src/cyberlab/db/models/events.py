"""events（phase2 §2.2 表 10）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Sequence,
    String,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base

# DDL §2.2：seq BIGSERIAL NOT NULL UNIQUE。
# BIGSERIAL 展开为 BIGINT + owned sequence `events_seq_seq` + DEFAULT nextval(...)。
# ORM 侧以显式 Sequence 表达该 owned sequence，序列名与 PostgreSQL BIGSERIAL 的
# 默认命名一致；Alembic 反射时识别"owned sequence + integer column"即视为 SERIAL，
# 且不比较序列 default（若额外写 server_default 会与反射结果产生伪 modify_default）。
_EVENTS_SEQ = Sequence("events_seq_seq")


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        CheckConstraint("visibility IN ('student','teacher','admin')", name="ck_events_visibility"),
        Index("ix_events_session_seq", "session_id", "seq"),
        Index("ix_events_type_created", "event_type", "created_at"),
        Index("ix_events_aggregate", "aggregate_type", "aggregate_id"),
        Index("ix_events_actor_id", "actor_id"),
        Index("ix_events_payload_gin", "payload_json", postgresql_using="gin"),
        {"comment": "不可变事件流；先落库再广播；SSE 按 seq 重放；payload schema 见 §3.8"},
    )

    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    seq: Mapped[int] = mapped_column(
        BigInteger,
        _EVENTS_SEQ,
        nullable=False,
        unique=True,
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    aggregate_type: Mapped[str] = mapped_column(String(32), nullable=False)
    aggregate_id: Mapped[str] = mapped_column(Text, nullable=False)
    session_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=True
    )
    actor_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    visibility: Mapped[str] = mapped_column(Text, nullable=False)
    payload_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="禁止 flag 明文、hidden 原文、完整 prompt、原始学生输入",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
