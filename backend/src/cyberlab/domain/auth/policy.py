"""用户名与强制改密策略（phase2 §5.19 / §5.14:2729）。"""
from __future__ import annotations

import re

USERNAME_PATTERN = re.compile(r"[0-9]{1,15}")
# must_change_password=true 时仅放行 me 与 change-password（phase2 §5.14:2729）。
PASSWORD_CHANGE_ALLOWED_PATHS = frozenset({
    "/api/v1/auth/me", "/api/v1/auth/change-password",
})


def is_valid_login_username(username: str) -> bool:
    return USERNAME_PATTERN.fullmatch(username) is not None


def password_change_allowed(path: str) -> bool:
    return path in PASSWORD_CHANGE_ALLOWED_PATHS
