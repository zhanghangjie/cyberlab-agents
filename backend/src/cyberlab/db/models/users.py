"""users（phase2 §2.2 表 1）。"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('student','teacher','admin')", name="ck_users_role"),
        CheckConstraint("status IN ('active','disabled')", name="ck_users_status"),
        CheckConstraint("auth_provider IN ('local','oidc')", name="ck_users_auth_provider"),
        CheckConstraint(
            "auth_provider <> 'local' OR password_hash IS NOT NULL",
            name="ck_users_local_password",
        ),
        Index("ux_users_username", "username", unique=True),
        Index(
            "ux_users_oidc_subject",
            "oidc_subject",
            unique=True,
            postgresql_where=text("oidc_subject IS NOT NULL"),
        ),
        Index("ux_users_student_no", "student_no", unique=True),
        Index("ix_users_role_status", "role", "status"),
        {"comment": "用户与认证主体；本地账号 + OIDC 预留；v1 关闭自助注册"},
    )

    user_id: Mapped[str] = mapped_column(Text, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Argon2id/bcrypt；local 必填，oidc 可空；初始密码只存哈希",
    )
    role: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str] = mapped_column(String(64), nullable=False)
    email: Mapped[str | None] = mapped_column(String(128), nullable=True)
    student_no: Mapped[str | None] = mapped_column(
        String(32),
        nullable=True,
        comment="学号；可空唯一；CSV 导入主键，展示为空时降级 username（C-10）",
    )
    status: Mapped[str] = mapped_column(Text, nullable=False, server_default=text("'active'"))
    auth_provider: Mapped[str] = mapped_column(
        Text, nullable=False, server_default=text("'local'")
    )
    oidc_subject: Mapped[str | None] = mapped_column(Text, nullable=True)
    must_change_password: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
        comment="一次性初始凭据首次登录必须改密；true 时仅允许 /auth/me 与 /auth/change-password（B-07）",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("now()")
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
