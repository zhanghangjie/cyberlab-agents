"""create_admin CLI 单元测试（W1-T09；不连接数据库）。"""
from __future__ import annotations

import io
import re

import pytest

from cyberlab.domain.auth.password import verify_password
from cyberlab.tools import create_admin

PASSWORD = "bootstrap-pass-123"


class _FakeSession:
    def __init__(self, existing=None, duplicate=False):
        self.existing, self.duplicate = existing, duplicate
        self.added, self.rolled_back = [], False

    async def __aenter__(self): return self

    async def __aexit__(self, *exc): return False

    async def commit(self): pass

    async def rollback(self): self.rolled_back = True


class _FakeRepository:
    def __init__(self, session): self.session = session

    async def get_by_username(self, username): return self.session.existing

    async def add(self, user):
        if self.session.duplicate: raise create_admin.DuplicateUsernameError("duplicate")
        self.session.added.append(user)
        return user


def _install(monkeypatch, session):
    monkeypatch.setattr(create_admin, "SessionFactory", lambda: session)
    monkeypatch.setattr(create_admin, "UsersRepository", _FakeRepository)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    monkeypatch.setenv(create_admin.PASSWORD_ENV, PASSWORD)
    return session


def test_hashes_password(monkeypatch):
    session = _install(monkeypatch, _FakeSession())
    assert create_admin.main(["--username", "0000000001"]) == 0
    user = session.added[0]
    assert verify_password(user.password_hash, PASSWORD) is True
    assert user.password_hash != PASSWORD
    assert re.fullmatch(r"usr_[0-9A-HJKMNP-TV-Z]{26}", user.user_id)


def test_requires_env_credentials(monkeypatch, capsys):
    monkeypatch.setattr(create_admin, "SessionFactory", lambda: pytest.fail("DB touched"))
    monkeypatch.delenv(create_admin.PASSWORD_ENV, raising=False)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert create_admin.main(["--username", "0000000001"]) != 0
    assert "PASSWORD_REQUIRED" in capsys.readouterr().err


def test_refuses_existing_admin(monkeypatch, capsys):
    session = _install(monkeypatch, _FakeSession(existing=object()))
    assert create_admin.main(["--username", "0000000001"]) == 1
    assert "USER_EXISTS" in capsys.readouterr().err and session.added == []
    session = _install(monkeypatch, _FakeSession(duplicate=True))
    assert create_admin.main(["--username", "0000000001"]) == 1
    assert "USER_EXISTS" in capsys.readouterr().err and session.rolled_back is True


def test_forces_password_change(monkeypatch):
    session = _install(monkeypatch, _FakeSession())
    assert create_admin.main(["--username", "0000000001"]) == 0
    user = session.added[0]
    assert (user.role, user.must_change_password) == ("admin", True)
    assert user.status == "active" and user.auth_provider == "local"


def test_no_password_in_output(monkeypatch, capsys):
    _install(monkeypatch, _FakeSession())
    assert create_admin.main(["--username", "0000000001"]) == 0
    captured = capsys.readouterr(); assert PASSWORD not in captured.out + captured.err
    _install(monkeypatch, _FakeSession(existing=object()))
    assert create_admin.main(["--username", "0000000001"]) != 0
    captured = capsys.readouterr(); assert PASSWORD not in captured.out + captured.err


def test_username_policy(monkeypatch, capsys):
    for username in ("abc", "", "1234567890123456", "１２３"):
        session = _install(monkeypatch, _FakeSession())
        assert create_admin.main(["--username", username]) == 1
        assert "VALIDATION_ERROR" in capsys.readouterr().err and session.added == []
    session = _install(monkeypatch, _FakeSession())
    assert create_admin.main(["--username", "0000000001"]) == 0
    assert session.added[0].username == "0000000001"
