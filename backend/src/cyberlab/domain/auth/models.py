"""auth 显式 Pydantic 模型（phase2 §3.5:1569,1635-1636 逐字字段；R-004）。"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ContractModel(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


# username 不做请求层 pattern/长度校验：格式不符按账号不存在处理，统一 401（§5.19）。
class LoginRequest(ContractModel):
    username: str
    password: str = Field(min_length=1, max_length=128)


class UserView(ContractModel):
    user_id: str
    username: str
    student_no: str | None
    display_name: str
    role: Literal["student", "teacher", "admin"]
    email: str | None
    status: Literal["active", "disabled"]
    auth_provider: Literal["local", "oidc"]
    must_change_password: bool
    created_at: datetime
    last_login_at: datetime | None


class LoginResponse(ContractModel):
    access_token: str
    token_type: Literal["bearer"]
    expires_in: int
    must_change_password: bool
    user: UserView


class ChangePasswordRequest(ContractModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordChangeResponse(ContractModel):
    changed: bool
    must_change_password: bool
