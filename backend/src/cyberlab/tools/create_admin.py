"""Bootstrap 管理员 CLI（W1-T09；phase2 §5.19；R-036）：密码绝不经 argv。"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import re
import secrets
import sys
import time

from cyberlab.common.db.repositories.users import DuplicateUsernameError, UsersRepository
from cyberlab.db.models.users import User
from cyberlab.db.session import SessionFactory
from cyberlab.domain.auth.password import hash_password

PASSWORD_ENV = "CYBERLAB_BOOTSTRAP_ADMIN_PASSWORD"
USERNAME_PATTERN = re.compile(r"^[0-9]{1,15}$")
ULID_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def _ulid() -> str:
    """usr_ + 26 位 Crockford Base32 ULID（48-bit 毫秒 + 80-bit 随机）。"""
    value = ((int(time.time() * 1000) & 0xFFFFFFFFFFFF) << 80) | secrets.randbits(80)
    return "usr_" + "".join(ULID_ALPHABET[(value >> (5 * i)) & 0x1F] for i in range(25, -1, -1))


def _read_password() -> str:
    password = os.environ.get(PASSWORD_ENV, "")
    if password:
        return password
    if sys.stdin.isatty():
        return getpass.getpass("Admin password: ")
    return sys.stdin.readline().rstrip("\r\n")


async def _create_admin(username: str, password: str) -> int:
    async with SessionFactory() as session:
        repository = UsersRepository(session)
        if await repository.get_by_username(username) is not None:
            print("USER_EXISTS", file=sys.stderr)
            return 1
        user = User(
            user_id=_ulid(),
            username=username,
            password_hash=hash_password(password),
            role="admin",
            display_name=username,
            status="active",
            auth_provider="local",
            must_change_password=True,
        )
        try:
            await repository.add(user)
            await session.commit()
        except DuplicateUsernameError:
            await session.rollback()
            print("USER_EXISTS", file=sys.stderr)
            return 1
        print(f"username={username}")
        print(f"user_id={user.user_id}")
        return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the initial CyberLab administrator.")
    parser.add_argument("--username", required=True)
    args = parser.parse_args(argv)
    if USERNAME_PATTERN.fullmatch(args.username) is None:
        print("VALIDATION_ERROR", file=sys.stderr)
        return 1
    password = _read_password()
    if not password:
        print("PASSWORD_REQUIRED", file=sys.stderr)
        return 1
    return asyncio.run(_create_admin(args.username, password))


if __name__ == "__main__":
    sys.exit(main())
