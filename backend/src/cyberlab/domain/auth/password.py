"""Argon2id 密码校验（argon2-cffi 默认参数；phase2 §5.14；W1-T01b/T06b）。"""
from __future__ import annotations

import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# PasswordHasher() 即 argon2-cffi 默认参数（argon2id, t=3, m=65536, p=4）；dummy 同参数。
PASSWORD_HASHER = PasswordHasher()
DUMMY_PASSWORD_HASH = PASSWORD_HASHER.hash("cyberlab-dummy-password")

ARGON2_MAX_CONCURRENCY = 4  # F2：事件循环外并发 Argon2 上限（模块常量，非配置键）
_ARGON2_SEMAPHORE = asyncio.Semaphore(ARGON2_MAX_CONCURRENCY)


def hash_password(password: str) -> str:
    return PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return PASSWORD_HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def hash_password_async(password: str) -> str:
    """默认 executor 执行同步 Argon2，进线程前以 Semaphore 限并发；只包 Argon2 调用（F2）。"""
    async with _ARGON2_SEMAPHORE:
        return await asyncio.to_thread(hash_password, password)


async def verify_password_async(password_hash: str, password: str) -> bool:
    async with _ARGON2_SEMAPHORE:
        return await asyncio.to_thread(verify_password, password_hash, password)
