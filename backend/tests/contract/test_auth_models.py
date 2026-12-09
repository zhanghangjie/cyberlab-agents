"""auth 模型契约：phase2 §3.5:1569,1635-1636 字段逐字（W1-T01b）。"""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from cyberlab.domain.auth.models import LoginRequest, LoginResponse, UserView


def _view(**overrides: object) -> UserView:
    fields: dict[str, object] = {
        "user_id": "usr_t01b", "username": "0000000001", "student_no": None, "display_name": "Test",
        "role": "student", "email": None, "status": "active", "auth_provider": "local",
        "must_change_password": False, "created_at": "2026-12-08T00:00:00Z", "last_login_at": None,
    }
    fields.update(overrides)
    return UserView(**fields)


def test_login_models_match_phase2() -> None:
    # LoginRequest.username 不做 pattern/min_length：字母/空/超 15 位都进入认证用例。
    for username in ("abc", "", "1234567890123456", "0000000001"):
        assert LoginRequest(username=username, password="p").username == username
    assert set(LoginRequest.model_fields) == {"username", "password"}
    for password in ("", "x" * 129):
        with pytest.raises(ValidationError):
            LoginRequest(username="1", password=password)
    with pytest.raises(ValidationError):
        LoginRequest(username="1", password="p", password_hash="leak")

    assert set(LoginResponse.model_fields) == {"access_token", "token_type", "expires_in",
                                               "must_change_password", "user"}
    assert set(UserView.model_fields) == {
        "user_id", "username", "student_no", "display_name", "role", "email",
        "status", "auth_provider", "must_change_password", "created_at", "last_login_at",
    }
    response = LoginResponse(access_token="t", token_type="bearer", expires_in=28800,
                             must_change_password=False, user=_view())
    assert response.model_dump()["user"]["role"] == "student"
    with pytest.raises(ValidationError):
        _view(password_hash="must-not-be-a-field")
    with pytest.raises(ValidationError):
        LoginResponse(access_token="t", token_type="Bearer", expires_in=1,
                      must_change_password=False, user=_view())
