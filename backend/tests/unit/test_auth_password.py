"""Argon2id 与 dummy 哈希单元测试（W1-T01b；不连接数据库）。"""
from __future__ import annotations

from cyberlab.domain.auth.password import (
    DUMMY_PASSWORD_HASH, PASSWORD_HASHER, hash_password, verify_password,
)


def test_argon2_verify() -> None:
    digest = hash_password("correct horse battery")
    assert digest.startswith("$argon2id$") and digest != hash_password("correct horse battery")  # 独立盐
    assert verify_password(digest, "correct horse battery") is True
    assert verify_password(digest, "wrong password") is False
    assert verify_password("not-a-valid-hash", "whatever") is False


def test_dummy_hash_for_unknown_user() -> None:
    """未知用户走与真实校验相同的 Argon2 参数；结构性验证，不断言墙钟。"""
    assert DUMMY_PASSWORD_HASH.startswith("$argon2id$")
    assert DUMMY_PASSWORD_HASH.split("$")[3] == PASSWORD_HASHER.hash("probe").split("$")[3]
    assert not verify_password(DUMMY_PASSWORD_HASH, "unknown-user-password")
