"""Argon2id 密码校验（argon2-cffi 默认参数；phase2 §5.14；W1-T01b）。"""
from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# PasswordHasher() 即 argon2-cffi 默认参数（argon2id, t=3, m=65536, p=4）；dummy 同参数。
PASSWORD_HASHER = PasswordHasher()
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash("cyberlab-dummy-password")


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False
