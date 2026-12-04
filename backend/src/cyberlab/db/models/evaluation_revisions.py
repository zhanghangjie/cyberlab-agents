"""evaluation_revisions（phase2 §2.2 表 21）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class EvaluationRevision(Base):
    __tablename__ = "evaluation_revisions"
    __table_args__ = (
        CheckConstraint(
            "revision_kind IN ('initial_review','score_adjustment','re_review')",
            name="ck_evaluation_revisions_kind",
        ),
        Index("ix_evaluation_revisions_evaluation", "evaluation_id"),
        Index("ix_evaluation_revisions_teacher", "teacher_id"),
        {"comment": "评估变更历史；re_review 至多一条，服务层据此拒绝第二次复评（C-04）"},
    )

    revision_id: Mapped[str] = mapped_column(Text, primary_key=True)
    evaluation_id: Mapped[str] = mapped_column(
        Text, ForeignKey("evaluations.evaluation_id", ondelete="RESTRICT"), nullable=False
    )
    teacher_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    revision_kind: Mapped[str] = mapped_column(Text, nullable=False)
    old_scores_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    new_scores_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
