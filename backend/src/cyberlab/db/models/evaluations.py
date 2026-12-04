"""evaluations（phase2 §2.2 表 20）。"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('auto_draft','missing_evidence','teacher_reviewed','confirmed','archived')",
            name="ck_evaluations_status",
        ),
        CheckConstraint(
            "(practical_score IS NULL OR practical_score BETWEEN 0 AND 100) "
            "AND process_penalty BETWEEN 0 AND 20 "
            "AND (innovation_score IS NULL OR innovation_score BETWEEN 0 AND 100) "
            "AND (teamwork_score IS NULL OR teamwork_score BETWEEN 0 AND 100) "
            "AND (literacy_score IS NULL OR literacy_score BETWEEN 0 AND 100) "
            "AND (weighted_total IS NULL OR weighted_total BETWEEN 0 AND 100) "
            "AND (status <> 'missing_evidence' OR practical_score IS NULL)",
            name="ck_evaluations_scores",
        ),
        CheckConstraint("version >= 1", name="ck_evaluations_version"),
        Index("ux_evaluations_session_id", "session_id", unique=True),
        Index("ix_evaluations_student_created", "student_id", text("created_at DESC")),
        Index("ix_evaluations_status", "status"),
        Index("ix_evaluations_teacher_id", "evaluator_teacher_id"),
        Index("ix_evaluations_weight_config_id", "weight_config_id"),
        {"comment": "评估；实战分确定性计算；practical 可为 NULL 表示无法计算，绝不按 0 分（遗漏-04）"},
    )

    evaluation_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    evaluator_teacher_id: Mapped[str | None] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="missing_evidence=证据缺失转教师复核；不得 LLM 补证据",
    )
    practical_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    process_penalty: Mapped[Decimal] = mapped_column(
        Numeric(5, 2),
        nullable=False,
        server_default=text("0"),
        comment="过程规范自动建议分，仅 evaluator 自动路径写入；教师不覆盖此列（A-11）",
    )
    innovation_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    teamwork_score: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2),
        nullable=True,
        comment="教师确认后的最终团队协作分（已自行考虑过程扣分；系统不二次扣）",
    )
    literacy_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    weighted_total: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    weight_config_id: Mapped[str] = mapped_column(
        Text,
        ForeignKey("weight_configs.weight_config_id", ondelete="RESTRICT"),
        nullable=False,
    )
    weights_snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    comment_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    evidence_refs: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB,
        nullable=True,
        comment='{"event_ids":[],"sim_step_ids":[],"artifact_ids":[],"message_ids":[],"missing_items":[],"formula_version":"v1"}；API evidence_refs 展平 event_ids，missing_evidence 取 missing_items（§5.9.5）',
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
