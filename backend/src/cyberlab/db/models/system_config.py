"""system_config（phase2 §2.2 表 24）。"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class SystemConfig(Base):
    __tablename__ = "system_config"
    __table_args__ = (
        CheckConstraint(
            r"config_key ~ '^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$'",
            name="ck_system_config_key",
        ),
        Index("ix_system_config_updated_by", "updated_by"),
        {"comment": "全局配置：配额/TTL/公式系数/Elo/预算/限流等；ConfigService 热加载；生效语义见 §5.13"},
    )

    config_key: Mapped[str] = mapped_column(Text, primary_key=True)
    config_json: Mapped[Any] = mapped_column(
        JSONB,
        nullable=False,
        comment="按 config_key 的结构；变更写 system.config_updated 事件；种子见 §2.3.2",
    )
    updated_by: Mapped[str | None] = mapped_column(
        Text,
        ForeignKey("users.user_id", ondelete="RESTRICT"),
        nullable=True,
        comment="最后修改管理员；system.config_updated 事件的 updated_by 同源",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
