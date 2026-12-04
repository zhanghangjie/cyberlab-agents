"""weight_configs（phase2 §2.2 表 6）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class WeightConfig(Base):
    __tablename__ = "weight_configs"
    __table_args__ = (
        CheckConstraint("scope IN ('global','class')", name="ck_weight_configs_scope"),
        CheckConstraint(
            "(scope = 'class' AND class_id IS NOT NULL) OR (scope <> 'class' AND class_id IS NULL)",
            name="ck_weight_configs_scope_class",
        ),
        CheckConstraint(
            "(config_json ? 'practical') AND (config_json ? 'innovation') "
            "AND (config_json ? 'teamwork') AND (config_json ? 'literacy') "
            "AND (config_json->>'practical')::numeric BETWEEN 0 AND 1 "
            "AND (config_json->>'innovation')::numeric BETWEEN 0 AND 1 "
            "AND (config_json->>'teamwork')::numeric BETWEEN 0 AND 1 "
            "AND (config_json->>'literacy')::numeric BETWEEN 0 AND 1 "
            "AND abs(((config_json->>'practical')::numeric + (config_json->>'innovation')::numeric "
            "+ (config_json->>'teamwork')::numeric + (config_json->>'literacy')::numeric) - 1.0000) <= 0.0001",
            name="ck_weight_configs_config",
        ),
        CheckConstraint("version >= 1", name="ck_weight_configs_version"),
        Index("ix_weight_configs_scope_class_active", "scope", "class_id", "is_active"),
        Index("ix_weight_configs_created_by", "created_by"),
        Index(
            "ux_weight_configs_global_active",
            "scope",
            unique=True,
            postgresql_where=text("scope = 'global' AND is_active = TRUE"),
        ),
        Index(
            "ux_weight_configs_class_version",
            "class_id",
            "version",
            unique=True,
            postgresql_where=text("scope = 'class'"),
        ),
        Index(
            "ux_weight_configs_class_active",
            "class_id",
            unique=True,
            postgresql_where=text("scope = 'class' AND is_active = TRUE"),
        ),
        {"comment": "四维权重配置（Evaluation_Config）；管理员 global、教师 class；v1 无 session 作用域（A-10）"},
    )

    weight_config_id: Mapped[str] = mapped_column(Text, primary_key=True)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    class_id: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("classes.class_id", ondelete="RESTRICT"),
        nullable=True,
        comment="scope=class 必填；global 为空；解析顺序仅 class > global",
    )
    config_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        comment='{"practical":0.5,"innovation":0.2,"teamwork":0.15,"literacy":0.15}；均 0-1 且和=1.0000',
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("1"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    effective_from: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_by: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
