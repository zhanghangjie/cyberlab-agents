"""code_artifacts（phase2 §2.2 表 18）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class CodeArtifact(Base):
    __tablename__ = "code_artifacts"
    __table_args__ = (
        CheckConstraint(
            "purpose IN ('log_parse','detection_rule','hardening_config','sim_helper','analysis_script')",
            name="ck_code_artifacts_purpose",
        ),
        CheckConstraint("language IN ('python','bash','yaml')", name="ck_code_artifacts_language"),
        CheckConstraint(
            "status IN ('draft','checked','rejected','executed','exec_failed')",
            name="ck_code_artifacts_status",
        ),
        Index("ix_code_artifacts_session_id", "session_id"),
        Index("ix_code_artifacts_student_id", "student_id"),
        Index("ix_code_artifacts_parent", "parent_artifact_id"),
        {"comment": "代码产物；DB status 在 API 映射 artifact_status；仅 active 会话可创建（C-08）"},
    )

    artifact_id: Mapped[str] = mapped_column(Text, primary_key=True)
    session_id: Mapped[str] = mapped_column(
        Text, ForeignKey("sessions.session_id", ondelete="RESTRICT"), nullable=False
    )
    student_id: Mapped[str] = mapped_column(
        Text, ForeignKey("users.user_id", ondelete="RESTRICT"), nullable=False
    )
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    code_text: Mapped[str] = mapped_column(Text, nullable=False)
    check_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    exec_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    parent_artifact_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("code_artifacts.artifact_id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
