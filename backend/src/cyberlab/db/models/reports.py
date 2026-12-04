"""reports（phase2 §2.2 表 22）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Report(Base):
    __tablename__ = "reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft','student_confirmed','teacher_reviewed','archived')",
            name="ck_reports_status",
        ),
        CheckConstraint("version >= 1", name="ck_reports_version"),
        Index("ux_reports_session_version", "session_id", "version", unique=True),
        Index("ix_reports_student_status", "student_id", "status"),
        Index("ix_reports_status", "status"),
        Index("ix_reports_evaluation_id", "evaluation_id"),
        {"comment": "报告版本；session_id+version 唯一；API 字段名 report_status"},
    )

    report_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    evaluation_id: Mapped[str] = mapped_column(
        Text, ForeignKey("evaluations.evaluation_id", ondelete="RESTRICT"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    status: Mapped[str] = mapped_column(Text, nullable=False)
    markdown_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sections_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    student_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    teacher_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
