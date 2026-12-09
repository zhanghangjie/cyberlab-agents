"""JWT HS256 签发/校验（phase2 §0.1；W1-T01b）。密钥来自 CYBERLAB_JWT_KEY 或 /run/secrets/jwt_key。"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid
from pathlib import Path

import jwt

JWT_ALGORITHM = "HS256"
JWT_KEY_ENV = "CYBERLAB_JWT_KEY"
JWT_KEY_FILE = "/run/secrets/jwt_key"
JWT_KEY_MIN_BYTES = 32
_PLACEHOLDER_MARKERS = ("example", "placeholder", "changeme", "change-me", "replace-me", "your-secret", "your-key")


class JwtKeyError(RuntimeError):
    """密钥缺失/过短/为示例占位值；消息不含密钥内容。"""


class TokenError(Exception):
    """令牌无效；``code`` 取 phase2 §3.2 错误码。"""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _read_jwt_key() -> str | None:
    value = os.environ.get(JWT_KEY_ENV)
    if value is None and Path(JWT_KEY_FILE).is_file():
        value = Path(JWT_KEY_FILE).read_text(encoding="utf-8")
    return value.strip() if value and value.strip() else None


def validate_jwt_key() -> str:
    """返回校验通过的密钥；缺失/过短/示例占位抛 ``JwtKeyError``（启动失败）。"""
    key = _read_jwt_key()
    if key is None:
        raise JwtKeyError("JWT key missing: set CYBERLAB_JWT_KEY or /run/secrets/jwt_key")
    if len(key.encode("utf-8")) < JWT_KEY_MIN_BYTES:
        raise JwtKeyError(f"JWT key too short: minimum {JWT_KEY_MIN_BYTES} bytes")
    if any(marker in key.lower() for marker in _PLACEHOLDER_MARKERS):
        raise JwtKeyError("JWT key is a placeholder value")
    return key


def password_fingerprint(password_hash: str) -> str:
    """§0.1：HMAC-SHA256(CYBERLAB_JWT_KEY, password_hash) hex 前 16 字符。"""
    return hmac.new(validate_jwt_key().encode("utf-8"), password_hash.encode("utf-8"),
                    hashlib.sha256).hexdigest()[:16]


def password_fingerprint_matches(claim: object, password_hash: str) -> bool:
    """常量时间比对 JWT ``pwd`` 与 DB password_hash 指纹（§0.1/R-034 D2）。"""
    return isinstance(claim, str) and hmac.compare_digest(
        claim.encode("utf-8", "surrogatepass"), password_fingerprint(password_hash).encode("ascii"))


def create_access_token(user_id: str, role: str, expires_in: int, password_hash: str) -> str:
    now = int(time.time())
    claims = {"sub": user_id, "role": role, "exp": now + int(expires_in), "jti": uuid.uuid4().hex,
              "pwd": password_fingerprint(password_hash)}
    return jwt.encode(claims, validate_jwt_key(), algorithm=JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, object]:
    """显式 algorithms，拒绝 none 与过期；失败抛 ``TokenError(code)``。"""
    try:
        payload = jwt.decode(token, validate_jwt_key(), algorithms=[JWT_ALGORITHM],
                             options={"require": ["exp", "sub", "role", "jti"]})
    except jwt.ExpiredSignatureError:
        raise TokenError("TOKEN_EXPIRED") from None
    except jwt.InvalidTokenError:
        raise TokenError("UNAUTHENTICATED") from None
    if not isinstance(payload.get("sub"), str) or not payload["sub"] or not isinstance(payload.get("role"), str):
        raise TokenError("UNAUTHENTICATED")
    return payload
