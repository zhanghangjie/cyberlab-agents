"""scenarios（phase2 §2.2 表 5）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class Scenario(Base):
    __tablename__ = "scenarios"
    __table_args__ = (
        CheckConstraint("kind IN ('web_attack','log_analysis')", name="ck_scenarios_kind"),
        CheckConstraint("status IN ('draft','published','retired')", name="ck_scenarios_status"),
        CheckConstraint("version >= 1", name="ck_scenarios_version"),
        CheckConstraint(
            "kind <> 'web_attack' OR image_ref IS NOT NULL", name="ck_scenarios_image"
        ),
        Index("ux_scenarios_code_version", "code", "version", unique=True),
        Index("ix_scenarios_kind_status", "kind", "status"),
        Index("ix_scenarios_created_by", "created_by"),
        Index("ix_scenarios_spec_gin", "spec_json", postgresql_using="gin"),
        {"comment": "场景定义；spec_json 五分区 + runtime + randomization，Schema 见 §2.7"},
    )

    scenario_id: Mapped[str] = mapped_column(Text, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    kind: Mapped[str] = mapped_column(Text, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    spec_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment="禁止整包返回；学生仅出 public 裁剪视图；hidden/npc_script/reference_paths/runtime 永不下发",
    )
    image_ref: Mapped[str | None] = mapped_column(
        Text, nullable=True, comment="镜像 digest；log_analysis 为空"
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'draft'"))
    target_skills: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
