"""terminal_tickets（phase2 §2.2 表 25）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import INET
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class TerminalTicket(Base):
    __tablename__ = "terminal_tickets"
    __table_args__ = (
        CheckConstraint("scope IN ('sandbox:terminal')", name="ck_terminal_tickets_scope"),
        CheckConstraint("expires_at > created_at", name="ck_terminal_tickets_expires"),
        CheckConstraint(
            "consumed_at IS NULL OR consumed_at >= created_at",
            name="ck_terminal_tickets_consumed",
        ),
        Index("ix_terminal_tickets_sandbox", "sandbox_id"),
        Index("ix_terminal_tickets_student", "student_id"),
        Index(
            "ix_terminal_tickets_expires",
            "expires_at",
            postgresql_where=text("consumed_at IS NULL"),
        ),
        {"comment": "终端票据台账；首次校验原子 UPDATE consumed_at；60s TTL；访问日志脱敏（B-03/S-08）"},
    )

    ticket_id: Mapped[str] = mapped_column(Text, primary_key=True)
    sandbox_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sandbox_sessions.sandbox_id", ondelete="RESTRICT"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    scope: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        server_default=text("'sandbox:terminal'"),
        comment="v1 仅 sandbox:terminal；票据绑定 sandbox_id+student_id+exp",
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        comment="一次性消费时间；非空即不可再用；SM 以 UPDATE ... WHERE consumed_at IS NULL 原子消费",
    )
    consumed_by_ip: Mapped[str | None] = mapped_column(
        INET,
        nullable=True,
        comment="消费方 IP，仅审计；不在学生可见事件/日志中回显",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
